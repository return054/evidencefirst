import datetime
import hashlib
import os
import re
import sys

import llm

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(HERE, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from data_analyst.io import load_records  # noqa: E402
from data_analyst.profile import profile_records  # noqa: E402
from data_analyst.analysis import numeric_summary, group_aggregate  # noqa: E402

SYSTEM_PROMPT_PATH = os.path.join(HERE, "prompts", "SYSTEM_PROMPT.md")
with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as _fh:
    SYSTEM_PROMPT = _fh.read()

ANALYSIS_REQUIRED = [
    "protocol_version",
    "task_id",
    "task_version",
    "analysis_version",
    "analyst",
    "submitted_at",
    "execution_status",
    "step_results",
    "findings",
    "evidence_references",
    "conclusion",
    "handoff_to_reviewer",
]


def validate_analysis(analysis):
    if not isinstance(analysis, dict):
        return "ANALYSIS 不是 JSON 对象"
    for key in ANALYSIS_REQUIRED:
        if key not in analysis:
            return f"缺少必填字段 {key}"
    if analysis.get("protocol_version") != "1.0.0":
        return "protocol_version 必须为 1.0.0"
    if analysis.get("execution_status") not in {"COMPLETED", "PARTIAL", "FAILED", "BLOCKED"}:
        return "execution_status 不合法"
    if not isinstance(analysis.get("findings"), list):
        return "findings 必须是数组"
    return None


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def run_analysis(task, log=None, conclusion_from_llm=False, feedback=None):
    """把统一 TASK.json 执行成 ANALYSIS.json，并返回 (analysis, evidence)。"""
    log = log or (lambda text, tag=None: None)
    task_id = task.get("task_id") or "TASK-UNKNOWN"
    task_version = task.get("task_version", "1.0.0")

    included = task.get("source_files") or []
    if not included:
        scope_included = task.get("scope", {}).get("included", []) if isinstance(task.get("scope"), dict) else []
        for item in scope_included:
            match = re.search(r"([\w./\\-]+\.(?:csv|json|jsonl|xlsx|xlsm))", str(item))
            if match:
                included.append(match.group(1))
    if not included:
        included = ["agents/analyst/cases/DA-001-sales/data/sales_sample.csv"]

    evidence = []
    findings = []
    step_results = []
    source_summary = []
    execution_log = []
    data_preview = []
    total_rows = 0

    for idx, rel in enumerate(included, start=1):
        path = rel if os.path.isabs(rel) else os.path.join(ROOT, rel)
        step_id = f"STEP-{idx:03d}"
        if not os.path.isfile(path):
            step_results.append({"step_id": step_id, "status": "FAILED", "summary": f"文件不存在: {rel}"})
            findings.append({
                "finding_id": f"FIND-{idx:03d}",
                "title": "数据源不可用",
                "classification": "UNKNOWN",
                "conclusion_status": "UNCONFIRMED",
                "description": f"文件不存在: {rel}",
                "evidence_ids": [],
            })
            continue

        try:
            records = load_records(path)
        except Exception as exc:
            step_results.append({"step_id": step_id, "status": "FAILED", "summary": str(exc)})
            findings.append({
                "finding_id": f"FIND-{idx:03d}",
                "title": "读取失败",
                "classification": "UNKNOWN",
                "conclusion_status": "UNCONFIRMED",
                "description": str(exc),
                "evidence_ids": [],
            })
            continue

        profile = profile_records(records)
        execution_log.append(f"load_records({rel}) -> {profile['record_count']} rows, {profile['field_count']} fields")
        data_preview.append({"file": rel, "rows": records[:5]})
        try:
            digest = hashlib.sha256()
            with open(path, "rb") as fh:
                for chunk in iter(lambda: fh.read(65536), b""):
                    digest.update(chunk)
            file_hash = digest.hexdigest()
            integrity_status = "HASHED"
        except OSError:
            file_hash = None
            integrity_status = "NOT_HASHED"
        ev_id = f"EVD-{idx:03d}"
        evidence.append({
            "evidence_id": ev_id,
            "task_id": task_id,
            "related_step_id": step_id,
            "evidence_type": "E1",
            "source": rel,
            "source_location": path,
            "collected_at": _now(),
            "collection_method": "load_records",
            "raw_reference": os.path.basename(path),
            "integrity_status": integrity_status,
            "integrity_hash": file_hash,
            "verification_status": "VERIFIED",
            "description": f"读取 {profile['record_count']} 行、{profile['field_count']} 字段",
        })
        source_summary.append({
            "data_id": ev_id,
            "name": rel,
            "row_count": profile["record_count"],
            "column_count": profile["field_count"],
            "sha256": file_hash,
        })
        total_rows += profile["record_count"]

        findings.append({
            "finding_id": f"FIND-{idx:03d}",
            "title": "数据画像",
            "classification": "FACT",
            "conclusion_status": "CONFIRMED",
            "description": (
                f"文件 {rel}：{profile['record_count']} 行、{profile['field_count']} 字段，"
                f"完全重复行 {profile.get('duplicate_row_count', 0)}"
            ),
            "evidence_ids": [ev_id],
        })

        n = idx
        num_fields = []
        for field, stat in profile.get("fields", {}).items():
            if "numeric" in stat:
                num_fields.append(field)
                n += 1
                summary = numeric_summary(records, field)
                execution_log.append(f"numeric_summary({field}) -> sum={summary['sum']}, mean={summary['mean']}, min={summary['min']}, max={summary['max']}")
                findings.append({
                    "finding_id": f"FIND-{n:03d}",
                    "title": f"数值统计：{field}",
                    "classification": "FACT",
                    "conclusion_status": "CONFIRMED",
                    "description": (
                        f"{field}: 有效 {summary['count']}，缺失/非数值 {summary['missing_or_non_numeric']}，"
                        f"均值 {summary['mean']}，最小 {summary['min']}，最大 {summary['max']}"
                    ),
                    "evidence_ids": [ev_id],
                })

        categorical = [
            field
            for field, stat in profile.get("fields", {}).items()
            if field not in num_fields and stat.get("observed_types")
            and set(stat["observed_types"]).issubset({"string", "null", "boolean"})
        ]
        objective = task.get("objective", "")
        want_total = any(k in objective for k in ("总", "合计", "销售额", "总量", "sum", "total"))
        want_group = any(k in objective for k in ("分", "分组", "按", "各", "group", "by"))

        if want_total and num_fields:
            field = num_fields[0]
            for candidate in num_fields:
                if any(k in candidate.lower() for k in ("amount", "金额", "sales", "销售", "revenue")):
                    field = candidate
                    break
            summary = numeric_summary(records, field)
            execution_log.append(f"numeric_summary({field}) -> sum={summary['sum']}, mean={summary['mean']}")
            n += 1
            findings.append({
                "finding_id": f"FIND-{n:03d}",
                "title": f"总额：{field}",
                "classification": "FACT",
                "conclusion_status": "CONFIRMED",
                "description": f"{field} 总和为 {summary['sum']}，有效记录 {summary['count']}",
                "evidence_ids": [ev_id],
            })

        if want_group and categorical and num_fields:
            group_by = None
            for candidate in categorical:
                if any(k in candidate.lower() for k in ("product", "产品", "category", "品类", "region", "地区", "type", "类型")):
                    group_by = candidate
                    break
            group_by = group_by or categorical[0]
            value_field = num_fields[0]
            for candidate in num_fields:
                if any(k in candidate.lower() for k in ("amount", "金额", "sales", "销售", "revenue")):
                    value_field = candidate
                    break
            groups = group_aggregate(records, group_by=group_by, value_field=value_field, operation="sum")
            execution_log.append(f"group_aggregate({group_by}, {value_field}, sum) -> " + json_dumps_compact(groups))
            n += 1
            findings.append({
                "finding_id": f"FIND-{n:03d}",
                "title": f"分组汇总：{group_by}",
                "classification": "FACT",
                "conclusion_status": "CONFIRMED",
                "description": "按 " + group_by + " 分组求和：" + json_dumps_compact(groups),
                "evidence_ids": [ev_id],
            })

        step_results.append({
            "step_id": step_id,
            "status": "SUCCEEDED",
            "summary": f"已读取并画像 {rel}",
            "evidence_ids": [ev_id],
        })
        log(f"[Analyst] 已分析 {rel}\n", "tool")

    execution_status = "COMPLETED" if step_results and all(s["status"] == "SUCCEEDED" for s in step_results) else "PARTIAL"
    conclusion = f"已分析 {len(included)} 个数据源，共 {total_rows} 行；详见 findings。"

    if conclusion_from_llm:
        try:
            data = llm.chat(
                [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": (
                            "请用一段话总结以下数据分析结论（只输出结论，不输出 JSON）：\n"
                            + json_dumps_compact(findings)
                        ),
                    },
                ]
            )
            conclusion = llm.message_content(data).strip() or conclusion
        except llm.LLMError:
            pass

    unresolved = [feedback] if feedback else []
    analysis = {
        "protocol_version": "1.0.0",
        "task_id": task_id,
        "task_version": task_version,
        "analysis_version": "1.0.0",
        "analyst": "Analyst Agent",
        "submitted_at": _now(),
        "execution_status": execution_status,
        "step_results": step_results,
        "findings": findings,
        "evidence_references": [e["evidence_id"] for e in evidence],
        "unresolved_issues": unresolved,
        "assumptions": [],
        "risk_observations": [],
        "conclusion": conclusion,
        "handoff_to_reviewer": True,
        "metric_definitions": [
            {"name": f["title"], "formula": "由 data_analyst.analysis 计算", "evidence_ids": f.get("evidence_ids", [])}
            for f in findings
        ],
        "source_summary": source_summary,
        "execution_log": execution_log,
        "data_preview": data_preview,
    }
    return analysis, evidence


def json_dumps_compact(obj):
    import json

    return json.dumps(obj, ensure_ascii=False)
