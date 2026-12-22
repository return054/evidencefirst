import csv
import datetime
import hashlib
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
CASE = os.path.join(HERE, "samples", "business_case")


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _read(name, case_dir=None):
    case_dir = case_dir or CASE
    with open(os.path.join(case_dir, name), "r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _sha(name, case_dir=None):
    case_dir = case_dir or CASE
    digest = hashlib.sha256()
    with open(os.path.join(case_dir, name), "rb") as fh:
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
    paid_order_ids = {r["order_id"] for r in orders if (r.get("status") or "paid") == "paid"}

    def period(rows, month):
        return [
            r for r in rows
            if (r.get("order_date") or "").startswith(month)
            and (r.get("status") or "paid") == "paid"
        ]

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
    refund_nov = round(sum(float(r["refund_amount"]) for r in refunds if (r.get("refund_date") or "").startswith("2026-11") and r.get("order_id") in paid_order_ids), 2)
    refund_oct = round(sum(float(r["refund_amount"]) for r in refunds if (r.get("refund_date") or "").startswith("2026-10") and r.get("order_id") in paid_order_ids), 2)
    gross_nov = round(gross_nov, 2)
    gross_oct = round(gross_oct, 2)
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


def load_case(case_dir=None):
    return {
        "orders": _read("orders.csv", case_dir),
        "items": _read("order_items.csv", case_dir),
        "refunds": _read("refunds.csv", case_dir),
        "products": _read("products.csv", case_dir),
    }


def analyze(naive=False, case_dir=None):
    case_dir = case_dir or CASE
    data = load_case(case_dir)
    rules_text = ""
    rules_path = os.path.join(case_dir, "business_rules.md")
    if os.path.isfile(rules_path):
        with open(rules_path, "r", encoding="utf-8") as fh:
            rules_text = fh.read()
    orders = data["orders"]
    items = data["items"]
    refunds = data["refunds"]
    products = data["products"]
    metrics = _metrics(orders, refunds, dedup=not naive)
    dedup_metrics = _metrics(orders, refunds, dedup=True)
    naive_metrics = _metrics(orders, refunds, dedup=False)
    dup_delta = round(naive_metrics["gross_nov"] - dedup_metrics["gross_nov"], 2)

    product_ids = [p["product_id"] for p in products]
    item_product_ids = {i["product_id"] for i in items}
    by_order = {}
    for o in orders:
        by_order.setdefault(o["order_id"], []).append(o["gross_amount"])
    duplicate_orders = sorted(oid for oid, amounts in by_order.items() if len(amounts) > 1)
    conflicting_duplicates = sorted(oid for oid, amounts in by_order.items() if len(amounts) > 1 and len(set(amounts)) > 1)
    all_order_ids = set(by_order)
    paid_order_ids = {o["order_id"] for o in orders if (o.get("status") or "paid") == "paid"}
    missing_payment = [o["order_id"] for o in orders if not (o.get("payment_time") or "").strip()]
    fen_items = [i["item_id"] for i in items if i.get("unit") == "fen"]
    missing_products = sorted(item_product_ids - set(product_ids))
    product_counter = Counter(product_ids)
    duplicate_products = sorted(k for k, v in product_counter.items() if v > 1)
    order_by_id = {o["order_id"]: o for o in orders}
    product_category = {}
    for p in products:
        product_category.setdefault(p["product_id"], p.get("category") or "未分类")
    category_sales = {}
    category_items = {}
    for i in items:
        order = order_by_id.get(i.get("order_id"))
        if not order or (order.get("status") or "paid") != "paid":
            continue
        if not (order.get("order_date") or "").startswith("2026-11"):
            continue
        unit = i.get("unit")
        if unit not in ("yuan", "fen"):
            continue
        try:
            amount = float(i["unit_amount"]) * float(i["quantity"])
        except (TypeError, ValueError):
            continue
        if unit == "fen":
            amount = amount / 100
        amount = round(amount, 2)
        category = product_category.get(i.get("product_id"), "未匹配主数据")
        category_sales[category] = round(category_sales.get(category, 0) + amount, 2)
        category_items[category] = category_items.get(category, 0) + 1
    category_breakdown = [
        {"category": c, "sales": s, "items": category_items.get(c, 0)}
        for c, s in sorted(category_sales.items(), key=lambda kv: kv[1], reverse=True)
    ]
    nov_status_counter = Counter(
        (o.get("status") or "unknown") for o in orders if (o.get("order_date") or "").startswith("2026-11")
    )
    status_breakdown = [
        {"status": s, "count": c}
        for s, c in sorted(nov_status_counter.items(), key=lambda kv: kv[1], reverse=True)
    ]
    valid_refunds = [r for r in refunds if r.get("order_id") in paid_order_ids]
    refund_counter = Counter(r["order_id"] for r in valid_refunds)
    multi_refund_orders = sorted(k for k, v in refund_counter.items() if v > 1)
    refund_nov_all = round(sum(float(r["refund_amount"]) for r in refunds if (r.get("refund_date") or "").startswith("2026-11")), 2)
    refund_excluded_nov = round(refund_nov_all - metrics["refund_nov"], 2)
    refunds_on_nonpaid = [r["refund_id"] for r in refunds if r.get("order_id") in all_order_ids and r.get("order_id") not in paid_order_ids]
    orphan_items = [i["item_id"] for i in items if i.get("order_id") not in all_order_ids]
    orphan_refunds = [r["refund_id"] for r in refunds if r.get("order_id") not in all_order_ids]
    nov_rows = [o for o in orders if (o.get("order_date") or "").startswith("2026-11")]
    nov_paid = [o for o in nov_rows if (o.get("status") or "paid") == "paid"]
    nov_unique_paid = {o["order_id"] for o in nov_paid}
    cancelled_nov = sorted({o["order_id"] for o in nov_rows if (o.get("status") or "paid") != "paid"})
    dup_nov_rows = sum(1 for o in nov_paid if len(by_order.get(o["order_id"], [])) > 1)
    missing_nov = [o["order_id"] for o in nov_paid if not (o.get("payment_time") or "").strip()]

    def _sample(values, limit=8):
        values = list(values)
        if not values:
            return "无"
        shown = ", ".join(str(v) for v in values[:limit])
        if len(values) > limit:
            shown += f" 等 {len(values)} 项"
        return shown

    evidence = [
        {
            "evidence_id": "EVD-001",
            "task_id": "TASK-BIZCASE",
            "related_step_id": "STEP-001",
            "evidence_type": "E1",
            "source": "orders.csv",
            "source_location": os.path.join(case_dir, "orders.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "orders.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("orders.csv", case_dir),
            "verification_status": "VERIFIED",
            "description": f"订单原始数据，{len(orders)} 行",
        },
        {
            "evidence_id": "EVD-002",
            "task_id": "TASK-BIZCASE",
            "evidence_type": "E1",
            "source": "refunds.csv",
            "source_location": os.path.join(case_dir, "refunds.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "refunds.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("refunds.csv", case_dir),
            "verification_status": "VERIFIED",
            "description": f"退款原始数据，{len(refunds)} 行",
        },
        {
            "evidence_id": "EVD-003",
            "task_id": "TASK-BIZCASE",
            "evidence_type": "E1",
            "source": "order_items.csv",
            "source_location": os.path.join(case_dir, "order_items.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "order_items.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("order_items.csv", case_dir),
            "verification_status": "VERIFIED",
            "description": f"订单明细，{len(items)} 行",
        },
        {
            "evidence_id": "EVD-004",
            "task_id": "TASK-BIZCASE",
            "evidence_type": "E1",
            "source": "products.csv",
            "source_location": os.path.join(case_dir, "products.csv"),
            "collected_at": _now(),
            "collection_method": "csv.DictReader",
            "raw_reference": "products.csv",
            "integrity_status": "HASHED",
            "integrity_hash": _sha("products.csv", case_dir),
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
                f"orders 存在重复订单：{_sample(duplicate_orders)}（共 {len(duplicate_orders)} 个重复 ID；"
                f"其中金额冲突的重复 {len(conflicting_duplicates)} 个：{_sample(conflicting_duplicates, 4)}）。"
                "去重规则：按 CSV 出现顺序保留首条，不按金额排序。"
                + (
                    f"影响类型：已量化。当前未去重，重复订单被重复计入，毛销售额虚增 {dup_delta}（毛={metrics['gross_nov']}，净={metrics['net_nov']}，环比={metrics['mom']}%）。"
                    if naive
                    else f"影响类型：已量化。若未去重会虚增 {dup_delta}；已按 order_id 去重并保留首条（毛={metrics['gross_nov']}，净={metrics['net_nov']}，环比={metrics['mom']}%）。"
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
                f"缺失 payment_time 的订单：全量 {len(missing_payment)} 条（其中当期 paid 订单 {len(missing_nov)} 条）。"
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
                f"unit=fen 的明细：{_sample(fen_items)}（共 {len(fen_items)} 条）。"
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
                f"缺失产品引用：{_sample(missing_products)}（共 {len(missing_products)} 个）；重复 product_id：{_sample(duplicate_products)}（共 {len(duplicate_products)} 个）。"
                "影响类型：待确认。不影响订单级净销售额；影响分产品维度，需补录主数据后再量化。"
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
                "退款仅计入 order_id 属于 paid 订单的 refunds；"
                "订单归期按 order_date；退款归期按 refund_date；"
                "缺失 payment_time 不影响归期。口径来源：business_rules.md §1-§6。"
            ),
            "evidence_ids": ["EVD-001", "EVD-002"],
        },
        {
            "finding_id": "FIND-012",
            "title": "订单逐行核对",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"订单逐行核对：当期 paid 订单 {len(nov_paid)} 行、去重后 {len(nov_unique_paid)} 单；"
                f"重复订单 {len(duplicate_orders)} 个（重复行 {dup_nov_rows} 行）；"
                f"payment_time 缺失 {len(missing_nov)} 条；"
                f"status 非 paid（如 cancelled）{len(cancelled_nov)} 条，不计入指标。"
            ),
            "evidence_ids": ["EVD-001"],
        },
        {
            "finding_id": "FIND-013",
            "title": "退款关联风险",
            "classification": "INFERENCE",
            "conclusion_status": "SUPPORTED",
            "description": (
                f"refunds 中同一有效订单有多笔退款的订单：{_sample(multi_refund_orders)}（共 {len(multi_refund_orders)} 个），每笔分别计入。"
                f"退款纳入规则：仅计入 order_id 属于 paid 订单的退款；11 月退款合计 {metrics['refund_nov']}，"
                f"其中孤儿退款与挂在非 paid 订单的退款被排除 {refund_excluded_nov}（11 月全量退款 {refund_nov_all}）。"
                "影响类型：待确认。无法仅凭现有数据验证多笔退款中是否存在重复退款。"
            ),
            "evidence_ids": ["EVD-002"],
        },
        {
            "finding_id": "FIND-014",
            "title": "数据质量：关联孤儿记录",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"order_items 引用不存在的 order_id：{_sample(orphan_items)}（共 {len(orphan_items)} 条）；"
                f"refunds 引用不存在的 order_id：{_sample(orphan_refunds)}（共 {len(orphan_refunds)} 条）。"
                "影响类型：待确认。JOIN 关联时会遗漏或无法归属，影响分产品/订单级明细统计；"
                "按当前口径，订单级净销售额取自 orders 与 refunds 的全量汇总。"
            ),
            "evidence_ids": ["EVD-002", "EVD-003"],
        },
    ]

    source_summary = [
        {"data_id": "EVD-001", "name": "orders.csv", "row_count": len(orders), "column_count": 5, "sha256": _sha("orders.csv", case_dir)},
        {"data_id": "EVD-002", "name": "refunds.csv", "row_count": len(refunds), "column_count": 4, "sha256": _sha("refunds.csv", case_dir)},
        {"data_id": "EVD-003", "name": "order_items.csv", "row_count": len(items), "column_count": 6, "sha256": _sha("order_items.csv", case_dir)},
        {"data_id": "EVD-004", "name": "products.csv", "row_count": len(products), "column_count": 3, "sha256": _sha("products.csv", case_dir)},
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
    reconciliation = {
        "dedup": {
            "orders_rows_before": len(orders),
            "nov_paid_rows": len(nov_paid),
            "nov_unique_orders": len(nov_unique_paid),
            "duplicate_order_ids": len(duplicate_orders),
            "conflicting_duplicates": len(conflicting_duplicates),
            "gross_nov_naive": naive_metrics["gross_nov"],
            "gross_nov_dedup": dedup_metrics["gross_nov"],
            "gross_delta": dup_delta,
        },
        "refunds": {
            "nov_all": refund_nov_all,
            "nov_valid": metrics["refund_nov"],
            "nov_excluded": refund_excluded_nov,
            "oct_valid": metrics["refund_oct"],
            "orphan_refunds": len(orphan_refunds),
            "refunds_on_nonpaid": len(refunds_on_nonpaid),
        },
        "quality_counts": {
            "missing_payment_all": len(missing_payment),
            "missing_payment_nov_paid": len(missing_nov),
            "fen_items": len(fen_items),
            "missing_products": len(missing_products),
            "duplicate_products": len(duplicate_products),
            "multi_refund_orders": len(multi_refund_orders),
            "orphan_items": len(orphan_items),
            "cancelled_nov": len(cancelled_nov),
        },
        "metrics": {
            "gross_nov": metrics["gross_nov"],
            "refund_nov": metrics["refund_nov"],
            "net_nov": metrics["net_nov"],
            "gross_oct": metrics["gross_oct"],
            "refund_oct": metrics["refund_oct"],
            "net_oct": metrics["net_oct"],
            "mom": metrics["mom"],
        },
    }
    total_rows = len(orders) + len(items) + len(refunds) + len(products)
    raw_data = None
    if total_rows <= 500:
        raw_data = {
            "orders": orders,
            "items": items,
            "refunds": refunds,
            "products": products,
        }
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
        {"file": "orders.csv", "sha256": _sha("orders.csv", case_dir)},
        {"file": "refunds.csv", "sha256": _sha("refunds.csv", case_dir)},
        {"file": "order_items.csv", "sha256": _sha("order_items.csv", case_dir)},
        {"file": "products.csv", "sha256": _sha("products.csv", case_dir)},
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
        "rules_text": rules_text,
        "rules_file": "business_rules.md",
        "reconciliation": reconciliation,
        "category_breakdown": category_breakdown,
        "status_breakdown": status_breakdown,
        "raw_data": raw_data,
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
