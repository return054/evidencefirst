import datetime
import json
import os

from agents.planner import planner
from agents.analyst import analyst
from agents.reviewer import reviewer


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _record(trace, step, payload):
    trace.append({"ts": _now(), "step": step, "payload": payload})


def build_review_input(task, analysis, evidence, user_request, round_num):
    return {
        "protocol_version": "1.0.0",
        "task_id": task.get("task_id"),
        "submission_id": f"SUB-{round_num + 1}",
        "review_round": round_num,
        "original_request": {"source": "USER", "content": user_request},
        "planner_task": {
            "task_id": task.get("task_id"),
            "task_version": task.get("task_version", "1.0.0"),
            "scope": task.get("scope", {}),
            "out_of_scope": task.get("scope", {}).get("excluded", []),
            "permissions": task.get("authorization", {}).get("allowed_actions", []),
            "analysis_questions": [task.get("objective", "")],
            "acceptance_criteria": task.get("acceptance_criteria", []),
            "metric_definitions": analysis.get("metric_definitions", []),
        },
        "analyst_report": {
            "analyst_id": "Analyst Agent",
            "execution_status": analysis.get("execution_status", "COMPLETED"),
            "summary": analysis.get("conclusion", "")
            + "\n"
            + "\n".join(f"{f['title']}: {f['description']}" for f in analysis.get("findings", [])),
            "completed_items": [f["title"] for f in analysis.get("findings", [])],
            "failed_items": [],
            "limitations": analysis.get("unresolved_issues") or ["基于当前数据集与基础描述统计，未做因果推断"],
            "declared_conclusions": [
                {
                    "finding_id": f["finding_id"],
                    "claim": f["description"],
                    "evidence_ids": f.get("evidence_ids", []),
                }
                for f in analysis.get("findings", [])
            ],
            "execution_log": analysis.get("execution_log", []),
            "data_preview": analysis.get("data_preview", []),
            "raw_data": analysis.get("raw_data"),
            "hash_records": analysis.get("hash_records", []),
            "reconciliation": analysis.get("reconciliation", {}),
            "business_rules_text": analysis.get("rules_text", ""),
            "rules_file": analysis.get("rules_file", "business_rules.md"),
            "script_version": "run_business_case.py v1.0",
            "source_hashes": analysis.get("source_hashes", []),
            "independent_recalc": analysis.get("independent_recalc", {}),
        },
        "data_assets": [
            {
                "data_id": item["data_id"],
                "name": item["name"],
                "source_type": "USER_FILE",
                "access_authorization": "CONFIRMED",
                "version_or_snapshot": task.get("task_version", "1.0.0"),
                "row_count_declared": item.get("row_count"),
                "column_count_declared": item.get("column_count"),
                "sha256_declared": item.get("sha256"),
            }
            for item in analysis.get("source_summary", [])
        ],
        "evidence_index": [
            {
                "evidence_id": e["evidence_id"],
                "type": "RAW_DATA",
                "source": e.get("source", ""),
                "location": e.get("source_location", ""),
                "description": e.get("description", ""),
                "collected_at": e.get("collected_at"),
                "data_version": task.get("task_version", "1.0.0"),
                "sha256": e.get("integrity_hash"),
                "verification_level": "OBSERVED",
                "contains_sensitive_data": False,
            }
            for e in evidence
        ],
        "analysis_manifest": {
            "analysis_type": ["DESCRIPTIVE_STATS"],
            "methods": ["profile_records", "numeric_summary", "group_aggregate"],
            "transformations": analysis.get("transformations", []),
            "outputs": [e["evidence_id"] for e in evidence],
            "execution_commands": ["agents/analyst/src/data_analyst/io.py", "profile.py", "analysis.py"],
        },
    }


def run(user_request, log=None, max_rounds=2, persist=False):
    log = log or (lambda text, tag=None: None)
    trace = []

    task = planner.plan(user_request)
    _record(trace, "PLANNER_TASK", task)
    log("[编排] Planner 已生成任务书\n", "ok")

    analysis, evidence = analyst.run_analysis(task, log)
    _record(trace, "ANALYST_ANALYSIS", {"analysis": analysis, "evidence": evidence})
    log("[编排] Analyst 已完成分析\n", "ok")

    review_input = build_review_input(task, analysis, evidence, user_request, 0)
    review = reviewer.review(review_input, log)
    _record(trace, "REVIEWER_REVIEW", review)
    log(f"[编排] Reviewer 裁决 {review.get('decision')}\n", "ok")

    round_num = 0
    while review.get("decision") == "REJECT" and round_num < max_rounds:
        round_num += 1
        feedback = " ".join(review.get("required_fixes") or ["补充证据"])
        analysis, evidence = analyst.run_analysis(task, log, feedback=feedback)
        _record(trace, "ANALYST_REWORK", {"round": round_num, "analysis": analysis, "evidence": evidence})
        review_input = build_review_input(task, analysis, evidence, user_request, round_num)
        review = reviewer.review(review_input, log)
        _record(trace, "REVIEWER_REVIEW", review)
        log(f"[编排] 第 {round_num} 轮返工后裁决 {review.get('decision')}\n", "ok")

    if review.get("decision") == "REJECT":
        review["decision"] = "BLOCKED"
        review["blocking_issues"] = review.get("blocking_issues", []) or []
        review["blocking_issues"].append("两轮返工后仍未通过，升级人工处理")
        review["final_answer"] = "两轮返工后仍未通过，需要人工介入。"
        _record(trace, "ESCALATE", {"reason": "max_rounds_exceeded"})
        log("[编排] 已达返工上限，升级处理\n", "error")

    result = {
        "task": task,
        "analysis": analysis,
        "evidence": evidence,
        "review": review,
        "trace": trace,
        "final_answer": review.get("final_answer", ""),
    }
    if persist:
        _persist(result, user_request)
    return result


def _persist(result, user_request):
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "workspace", "runs")
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    with open(os.path.join(out_dir, f"run_{stamp}.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, f"run_{stamp}.trace.jsonl"), "w", encoding="utf-8") as fh:
        for entry in result["trace"]:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"[落盘] workspace/runs/run_{stamp}.json 与 trace.jsonl")


def run_cli(user_request):
    result = run(user_request, log=lambda text, tag=None: print(text, end=""), persist=True)
    print("\n===== 最终裁决 =====")
    print(json.dumps(result["review"], ensure_ascii=False, indent=2))
    print("\n===== 最终回答 =====")
    print(result["final_answer"])
    return result


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        run_cli(" ".join(sys.argv[1:]))
    else:
        run_cli("分析 agents/analyst/cases/DA-001-sales/data/sales_sample.csv")
