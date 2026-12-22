import datetime
import json
import os

import llm

HERE = os.path.dirname(os.path.abspath(__file__))
SYSTEM_PROMPT_PATH = os.path.join(HERE, "01_SYSTEM_PROMPT.md")
with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as _fh:
    SYSTEM_PROMPT = _fh.read()

VERDICT_MAP = {"PASS": "PASS", "RETURN": "REJECT", "BLOCKED": "BLOCKED", "FAIL": "FAIL"}
SEVERITY_MAP = {"P0": "S0", "P1": "S1", "P2": "S2", "P3": "S3"}

REVIEW_REQUIRED = [
    "protocol_version",
    "task_id",
    "task_version",
    "analysis_version",
    "review_version",
    "reviewer",
    "reviewed_at",
    "decision",
    "checks",
    "findings",
    "final_answer",
]

REVIEW_OUTPUT_CONTRACT = """
必须只输出一个 JSON 对象，字段如下（不要输出其它字段）：

{
  "protocol_version": "3.0.0",
  "task_id": "任务ID",
  "submission_id": "提交ID",
  "reviewer": "Reviewer Agent",
  "review_round": 0,
  "verdict": "PASS / RETURN / BLOCKED",
  "overall_status": "APPROVED / NEEDS_REVISION / BLOCKED",
  "input_completeness": "COMPLETE / PARTIAL / INSUFFICIENT",
  "analysis_modes": ["DESCRIPTIVE_STATS"],
  "requirement_checks": [
    {"requirement_id": "REQ-1", "status": "VERIFIED", "mandatory": true, "evidence_ids": ["EVD-1"], "reason": "说明"}
  ],
  "data_quality_checks": [],
  "transformation_checks": [],
  "statistical_checks": [],
  "visualization_checks": [],
  "conclusion_checks": [],
  "reproducibility_checks": [],
  "security_checks": [],
  "evidence_checks": [
    {"evidence_id": "EVD-1", "status": "VERIFIED", "reliability": "HIGH", "verification_level": "INDEPENDENTLY_VERIFIED", "reason": "说明"}
  ],
  "findings": [
    {
      "finding_id": "FIND-1",
      "category": "DATA_QUALITY",
      "severity": "P0 / P1 / P2 / P3",
      "status": "OPEN / RESOLVED / NEW / PARTIALLY_RESOLVED",
      "owner": "PLANNER / ANALYST / USER / EXTERNAL",
      "description": "问题描述",
      "impact": "实际影响",
      "evidence_ids": ["EVD-1"],
      "required_action": "修复要求",
      "verification_method": "复核方式"
    }
  ],
  "risk_assessment": {
    "data_quality_risk": "LOW / MEDIUM / HIGH / CRITICAL",
    "statistical_validity_risk": "LOW",
    "privacy_risk": "LOW",
    "scope_violation": false,
    "unresolved_p0_p1": 0,
    "overall_risk": "LOW"
  },
  "repair": {"allowed": true, "rounds_used": 0, "max_rounds": 2, "instructions": ["修复要求"]},
  "release_conditions": [],
  "limitations": [],
  "review_summary": "一句话结论",
  "final_authorization": true
}

要求：verdict 只能是 PASS/RETURN/BLOCKED；severity 只能是 P0-P3；status 枚举必须按上面给出的取值；每条 finding 必须给出 description、impact、required_action。证据不足时 verdict 用 BLOCKED，不要编造证据 ID。
"""


def _map_status(status):
    if status == "NOT_APPLICABLE":
        return "NOT_APPLICABLE"
    if status in ("VERIFIED", "PARTIALLY_VERIFIED", "INDEPENDENTLY_VERIFIED"):
        return "PASS"
    if status == "CONTRADICTED":
        return "FAIL"
    return "BLOCKED"


def to_unified(out, task_version, analysis_version):
    decision = VERDICT_MAP.get(out.get("verdict"), "BLOCKED")
    checks = []
    for dim in (
        "requirement_checks",
        "data_quality_checks",
        "transformation_checks",
        "statistical_checks",
        "visualization_checks",
        "conclusion_checks",
        "reproducibility_checks",
        "security_checks",
        "evidence_checks",
    ):
        for item in out.get(dim) or []:
            checks.append({
                "check_id": item.get("requirement_id") or item.get("evidence_id") or item.get("check_id") or "CHK",
                "status": _map_status(item.get("status")),
                "evidence_refs": item.get("evidence_ids") or item.get("evidence_refs") or [],
                "note": item.get("reason") or "",
            })

    findings = []
    for item in out.get("findings") or []:
        severity = SEVERITY_MAP.get(item.get("severity"), "S3")
        findings.append({
            "finding_id": item.get("finding_id") or f"FIND-{len(findings) + 1}",
            "severity": severity,
            "description": item.get("description") or "",
            "impact": item.get("impact") or "",
            "evidence_refs": item.get("evidence_ids") or [],
            "violated_rule": item.get("category") or "",
            "required_action": item.get("required_action") or "",
            "blocks_release": severity in ("S0", "S1"),
        })

    repair = out.get("repair") or {}
    blocking_issues = [f["description"] for f in findings if f["blocks_release"]]
    unified = {
        "protocol_version": "1.0.0",
        "task_id": out.get("task_id") or "TASK-UNKNOWN",
        "task_version": task_version,
        "analysis_version": analysis_version,
        "review_version": f"1.{out.get('review_round', 0)}.0",
        "reviewer": out.get("reviewer") or "Reviewer Agent",
        "reviewed_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "decision": decision,
        "checks": checks,
        "findings": findings,
        "blocking_issues": blocking_issues,
        "required_fixes": repair.get("instructions") or [],
        "resubmission": {
            "allowed": bool(repair.get("allowed", decision == "REJECT")),
            "round": repair.get("rounds_used", out.get("review_round", 0)),
            "maximum_rounds": 2,
        },
        "final_answer": out.get("review_summary") or out.get("final_answer") or "",
    }
    return unified


def validate_review(review):
    if not isinstance(review, dict):
        return "REVIEW 不是 JSON 对象"
    for key in REVIEW_REQUIRED:
        if key not in review:
            return f"缺少必填字段 {key}"
    if review.get("protocol_version") != "1.0.0":
        return "protocol_version 必须为 1.0.0"
    if review.get("decision") not in {"PASS", "REJECT", "BLOCKED", "FAIL"}:
        return "decision 不合法"
    if not isinstance(review.get("checks"), list) or not isinstance(review.get("findings"), list):
        return "checks/findings 必须是数组"
    return None


def review(review_input, log=None):
    log = log or (lambda text, tag=None: None)
    planner_task = review_input.get("planner_task") or {}
    task_version = planner_task.get("task_version", "1.0.0")
    analysis_version = planner_task.get("task_version", "1.0.0")

    user_msg = (
        "请复核以下数据分析审查包，只输出符合 04_REVIEW_RESULT.schema.json 的单个 JSON 对象。\n"
        + REVIEW_OUTPUT_CONTRACT
        + "\n\n审查包内容：\n"
        + json.dumps(review_input, ensure_ascii=False)
    )
    out = llm.json_chat(
        [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_msg}],
        temperature=0,
    )
    log(f"[Reviewer] 原始裁决 {out.get('verdict')}\n", "tool")
    unified = to_unified(out, task_version, analysis_version)
    error = validate_review(unified)
    if error:
        raise llm.LLMError(f"Reviewer 输出不合规：{error}")
    return unified
