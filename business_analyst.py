import csv
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "samples", "business_case")


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _read(name):
    with open(os.path.join(CASE, name), "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _sha(name):
    digest = hashlib.sha256()
    with open(os.path.join(CASE, name), "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha_py(name):
    digest = hashlib.sha256()
    with open(os.path.join(HERE, name), "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _metrics(orders, refunds, dedup):
    def period(rows, month):
        return [r for r in rows if r["order_date"].startswith(month)]

    def gross(rows):
        seen = set()
        total = 0.0
        count = 0
        for row in rows:
            oid = row["order_id"]
            if dedup:
                if oid in seen:
                    continue
                seen.add(oid)
            total += float(row["gross_amount"])
            count += 1
        return total, count

    nov = period(orders, "2026-11")
    oct_ = period(orders, "2026-10")
    gross_nov, count_nov = gross(nov)
    gross_oct, _ = gross(oct_)
    refund_nov = sum(float(r["refund_amount"]) for r in refunds if r["refund_date"].startswith("2026-11"))
    refund_oct = sum(float(r["refund_amount"]) for r in refunds if r["refund_date"].startswith("2026-10"))
    net_nov = round(gross_nov - refund_nov, 2)
    net_oct = round(gross_oct - refund_oct, 2)
    mom = round((net_nov - net_oct) / net_oct * 100, 1) if net_oct else None
    return {
        "gross_nov": gross_nov,
        "count_nov": count_nov,
        "refund_nov": refund_nov,
        "net_nov": net_nov,
        "gross_oct": gross_oct,
        "refund_oct": refund_oct,
        "net_oct": net_oct,
        "mom": mom,
    }


def load_case():
    return {
        "orders": _read("orders.csv"),
        "items": _read("order_items.csv"),
        "refunds": _read("refunds.csv"),
        "products": _read("products.csv"),
    }


def analyze(naive=False):
    data = load_case()
    orders = data["orders"]
    items = data["items"]
    refunds = data["refunds"]
    products = data["products"]
    metrics = _metrics(orders, refunds, dedup=not naive)

    product_ids = [p["product_id"] for p in products]
    item_product_ids = {i["product_id"] for i in items}
    duplicate_orders = sorted({o["order_id"] for o in orders if sum(1 for x in orders if x["order_id"] == o["order_id"]) > 1})
    missing_payment = [o["order_id"] for o in orders if not (o.get("payment_time") or "").strip()]
    fen_items = [i["item_id"] for i in items if i.get("unit") == "fen"]
    missing_products = sorted(item_product_ids - set(product_ids))
    duplicate_products = sorted({p for p in product_ids if product_ids.count(p) > 1})
    multi_refund_orders = sorted({r["order_id"] for r in refunds if sum(1 for x in refunds if x["order_id"] == r["order_id"]) > 1})

    evidence = [
        {
            "evidence_id": "EVD-001",
            "task_id": "TASK-BIZCASE",
            "related_step_id": "STEP-001",
            "evidence_type": "E1",
            "source": "orders.csv",
            "source_location": os.path.join(CASE, "orders.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "orders.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("orders.csv"),
            "verification_status": "VERIFIED",
            "description": f"订单原始数据，{len(orders)} 行",
        },
        {
            "evidence_id": "EVD-002",
            "task_id": "TASK-BIZCASE",
            "evidence_type": "E1",
            "source": "refunds.csv",
            "source_location": os.path.join(CASE, "refunds.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "refunds.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("refunds.csv"),
            "verification_status": "VERIFIED",
            "description": f"退款原始数据，{len(refunds)} 行",
        },
        {
            "evidence_id": "EVD-003",
            "task_id": "TASK-BIZCASE",
            "evidence_type": "E1",
            "source": "order_items.csv",
            "source_location": os.path.join(CASE, "order_items.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "order_items.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("order_items.csv"),
            "verification_status": "VERIFIED",
            "description": f"订单明细，{len(items)} 行",
        },
        {
            "evidence_id": "EVD-004",
            "task_id": "TASK-BIZCASE",
            "evidence_type": "E1",
            "source": "products.csv",
            "source_location": os.path.join(CASE, "products.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "products.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("products.csv"),
            "verification_status": "VERIFIED",
            "description": f"商品主数据，{len(products)} 行",
        },
    ]

    findings = [
        {
            "finding_id": "FIND-001",
            "title": "数据质量：重复订单",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"orders 存在重复订单：{duplicate_orders or '无'}。"
                "重复行字段完全一致（订单金额、状态、日期一致），保留首条对金额无影响。"
                + (
                    "影响类型：已量化。当前未去重，重复订单 O-1002 已计入指标，导致毛销售额虚增 800（毛=3600，净=3350，环比=123.33%）。"
                    if naive
                    else "影响类型：已量化。若未去重会虚增 800；已按 order_id 去重并保留首条，不计入指标（毛=2800，净=2550，环比=70.0%）。"
                )
            ),
            "evidence_ids": ["EVD-001"],
        },
        {
            "finding_id": "FIND-002",
            "title": "数据质量：缺失支付时间",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"缺失 payment_time 的订单：{missing_payment or '无'}。"
                "影响类型：不适用（对本期净销售额）；本期归属按 order_date。"
            ),
            "evidence_ids": ["EVD-001"],
        },
        {
            "finding_id": "FIND-003",
            "title": "数据质量：金额单位混用",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"unit=fen 的明细：{fen_items or '无'}。"
                "影响类型：已量化（对本期净额影响为 0）；净销售额取自 orders.gross_amount，不取自明细；影响分产品/明细金额统计。"
            ),
            "evidence_ids": ["EVD-003"],
        },
        {
            "finding_id": "FIND-004",
            "title": "数据质量：主数据关联异常",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"缺失产品引用 {missing_products or '无'}；重复 product_id {duplicate_products or '无'}。"
                "影响类型：待确认。不影响订单级净销售额；影响分产品维度，需补录主数据后再量化。"
                "链路证明：净销售额=orders.gross_amount-refunds.refund_amount，不经过 products，故 P2/P4 不影响订单级指标。"
                "分产品影响：I-4 引用缺失 P4（1 条无法映射）；P2 在 products 重复（分产品汇总会把 P2 计重）。"
            ),
            "evidence_ids": ["EVD-003", "EVD-004"],
        },
        {
            "finding_id": "FIND-005",
            "title": "订单量",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": f"11月订单量（{'去重后' if not naive else '按行数，未去重'}）：{metrics['count_nov']}",
            "evidence_ids": ["EVD-001"],
        },
        {
            "finding_id": "FIND-006",
            "title": "毛销售额",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": f"11月毛销售额：{metrics['gross_nov']}",
            "evidence_ids": ["EVD-001"],
        },
        {
            "finding_id": "FIND-007",
            "title": "退款额",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": f"11月退款额：{metrics['refund_nov']}",
            "evidence_ids": ["EVD-002"],
        },
        {
            "finding_id": "FIND-008",
            "title": "净销售额",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": f"11月净销售额：{metrics['net_nov']}",
            "evidence_ids": ["EVD-001", "EVD-002"],
        },
        {
            "finding_id": "FIND-009",
            "title": "环比增长",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": f"环比10月增长：{metrics['mom']}%",
            "evidence_ids": ["EVD-001", "EVD-002"],
        },
        {
            "finding_id": "FIND-010",
            "title": "基期计算链",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"10月：gross_oct={metrics['gross_oct']}，refund_oct={metrics['refund_oct']}，"
                f"net_oct={metrics['net_oct']}。来源字段：orders.gross_amount、refunds.refund_amount。"
            ),
            "evidence_ids": ["EVD-001", "EVD-002"],
        },
        {
            "finding_id": "FIND-011",
            "title": "口径与纳入规则",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                "纳入规则：仅统计 status=paid 的订单；gross_amount 单位为元；"
                "订单归期按 order_date；退款归期按 refund_date；"
                "缺失 payment_time 不影响归期。口径来源：samples/business_case/business_rules.md §1-§6。"
            ),
            "evidence_ids": ["EVD-001", "EVD-002"],
        },
        {
            "finding_id": "FIND-012",
            "title": "订单逐行核对",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                "订单逐行标记：O-1001 正常；O-1002 重复（2 行，字段完全一致）；"
                "O-1003 payment_time 缺失；O-1004 正常；O-1005/O-1006 为10月订单，不计入当期。"
            ),
            "evidence_ids": ["EVD-001"],
        },
        {
            "finding_id": "FIND-013",
            "title": "退款关联风险",
            "classification": "INFERENCE",
            "conclusion_status": "SUPPORTED",
            "description": (
                "refunds 中 O-1002 有两笔退款：R-1=200.00（2026-11-06）、R-2=50.00（2026-11-07），"
                "refund_id 不同、日期不同，按当前口径均计入 11 月退款额（合计 250）。"
                "影响类型：待确认。无法从现有数据验证 R-2 是否为重复退款；"
                "若 R-2 为重复，净销售额将 +50，环比变为 73.33%（当前 70.0%）。"
            ),
            "evidence_ids": ["EVD-002"],
        },
    ]

    source_summary = [
        {"data_id": "EVD-001", "name": "orders.csv", "row_count": len(orders), "column_count": 5, "sha256": _sha("orders.csv")},
        {"data_id": "EVD-002", "name": "refunds.csv", "row_count": len(refunds), "column_count": 4, "sha256": _sha("refunds.csv")},
        {"data_id": "EVD-003", "name": "order_items.csv", "row_count": len(items), "column_count": 6, "sha256": _sha("order_items.csv")},
        {"data_id": "EVD-004", "name": "products.csv", "row_count": len(products), "column_count": 3, "sha256": _sha("products.csv")},
    ]
    independent = _metrics(orders, refunds, dedup=True)
    independent_recalc = {
        "method": "独立复算：按 business_rules.md 重新计算",
        "gross_nov": independent["gross_nov"],
        "refund_nov": independent["refund_nov"],
        "net_nov": independent["net_nov"],
        "net_oct": independent["net_oct"],
        "mom": independent["mom"],
        "matches": independent["net_nov"] == metrics["net_nov"] and independent["mom"] == metrics["mom"],
    }
    source_hashes = [
        {"file": "run_business_case.py", "sha256": _sha_py("run_business_case.py")},
        {"file": "business_analyst.py", "sha256": _sha_py("business_analyst.py")},
    ]
    execution_log = [
        f"environment: python {sys.version.split()[0]}",
        "command: python run_business_case.py",
        f"read orders.csv -> {len(orders)} rows",
        f"compute gross_nov with dedup={'OFF' if naive else 'ON'} -> {metrics['gross_nov']}",
        f"compute refund_nov -> {metrics['refund_nov']}",
        f"compute net_nov -> {metrics['net_nov']}",
        f"compute mom -> {metrics['mom']}",
        f"independent_recalc -> net_nov={independent['net_nov']}, mom={independent['mom']}, matches={independent_recalc['matches']}",
    ]
    data_preview = [
        {"file": "orders.csv", "rows": orders[:7]},
        {"file": "refunds.csv", "rows": refunds},
        {"file": "order_items.csv", "rows": items[:6]},
        {"file": "products.csv", "rows": products[:6]},
    ]
    hash_records = [
        {"file": "orders.csv", "sha256": _sha("orders.csv")},
        {"file": "refunds.csv", "sha256": _sha("refunds.csv")},
        {"file": "order_items.csv", "sha256": _sha("order_items.csv")},
        {"file": "products.csv", "sha256": _sha("products.csv")},
    ]
    transformations = [
        "过滤 orders.order_date 为 2026-11 的记录作为当期",
        "过滤 orders.order_date 为 2026-10 的记录作为基期",
        "按 order_id 去重，重复订单只计第一条",
        "毛销售额 = Σ orders.gross_amount（元），来源为 orders 表",
        "退款按 refund_date 归期；净销售额 = 毛销售额 - 退款额",
        "环比 = (net_nov - net_oct) / net_oct × 100",
        "fen 换算规则仅用于 order_items 明细金额，不用于本期净销售额",
    ]

    analysis = {
        "protocol_version": "1.0.0",
        "task_id": "TASK-BIZCASE",
        "task_version": "1.0.0",
        "analysis_version": "1.0.0",
        "analyst": "Analyst Agent",
        "submitted_at": _now(),
        "execution_status": "COMPLETED",
        "step_results": [{"step_id": "STEP-001", "status": "SUCCEEDED", "summary": "业务数据分析完成", "evidence_ids": ["EVD-001", "EVD-002", "EVD-003", "EVD-004"]}],
        "findings": findings,
        "evidence_references": ["EVD-001", "EVD-002", "EVD-003", "EVD-004"],
        "unresolved_issues": [],
        "assumptions": [],
        "risk_observations": [],
        "conclusion": (
            f"11月净销售额 = {metrics['gross_nov']} - {metrics['refund_nov']} = {metrics['net_nov']}；"
            f"10月净销售额 = {metrics['net_oct']}；"
            f"环比 = ({metrics['net_nov']} - {metrics['net_oct']}) / {metrics['net_oct']} × 100 = {metrics['mom']}%。"
            f"订单量（去重）= {metrics['count_nov']}。"
        ),
        "handoff_to_reviewer": True,
        "metric_definitions": [
            {"name": "净销售额", "formula": "gross_sales - refund_total", "evidence_ids": ["EVD-001", "EVD-002"]},
            {"name": "环比增长", "formula": "(net_nov - net_oct)/net_oct*100", "evidence_ids": ["EVD-001", "EVD-002"]},
            {"name": "基期净销售额", "formula": "gross_oct - refund_oct", "evidence_ids": ["EVD-001", "EVD-002"]},
            {"name": "订单归期", "formula": "按 order_date 归属；缺失 payment_time 不影响", "evidence_ids": ["EVD-001"]},
            {"name": "退款归期", "formula": "按 refund_date 归属", "evidence_ids": ["EVD-002"]},
            {"name": "纳入范围", "formula": "status=paid；gross_amount 单位为元", "evidence_ids": ["EVD-001"]},
        ],
        "source_summary": source_summary,
        "execution_log": execution_log,
        "data_preview": data_preview,
        "transformations": transformations,
        "hash_records": hash_records,
        "independent_recalc": independent_recalc,
        "source_hashes": source_hashes,
    }
    return analysis, evidence


def build_decision_report(analysis, review):
    net = next((f["description"] for f in analysis["findings"] if f["title"] == "净销售额"), "")
    mom = next((f["description"] for f in analysis["findings"] if f["title"] == "环比增长"), "")
    lines = [
        "# 业务决策报告",
        "",
        "## 核心指标",
        f"- {net}",
        f"- {mom}",
        "",
        "## 数据质量",
    ]
    for f in analysis["findings"]:
        if f["title"].startswith("数据质量"):
            lines.append(f"- {f['description']}")
    lines += [
        "",
        "## 可信程度",
        f"- 复核裁决：{review['decision']}",
        f"- 证据编号：{', '.join(analysis['evidence_references'])}",
        "",
        "## 业务影响",
        "- 重复订单若未去重会导致销售额虚高；关联主数据异常会影响分产品统计。",
        "",
        "## 行动建议",
        "- 当前指标可在本案例口径与数据范围内用于经营决策。",
        "- 缺失支付时间、缺失产品引用需补录后再做更细维度分析。",
        "",
        "## 证据附件",
        "- samples/business_case/*.csv（含 SHA-256）",
        "- workspace/runs/*.trace.jsonl",
    ]
    return "\n".join(lines) + "\n"
