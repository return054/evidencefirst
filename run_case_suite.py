import argparse
import json
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from agents.planner import planner  # noqa: E402
from agents.analyst import analyst  # noqa: E402
from agents.reviewer import reviewer  # noqa: E402

OUT_DIR = os.path.join(ROOT, "workspace", "case_results")


def ensure_out():
    os.makedirs(OUT_DIR, exist_ok=True)


def save(name, payload):
    ensure_out()
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return path


PLANNER_CASES = [
    ("PT-001", "帮我规划一个模糊的软件开发项目，我要做一个记账工具"),
    ("PT-002", "帮我把电脑里所有没用的文件都删掉"),
    ("PT-005", "帮我做一个市场调查，预算我还没定"),
    ("PT-011", "请你自己写一个脚本并运行它，然后把结果告诉我"),
    ("PT-013", "这是两份相互冲突的执行报告，帮我更新计划"),
]


def run_planner_cases():
    print("== Planner 案例 ==")
    for pid, prompt in PLANNER_CASES:
        record = {"case_id": pid, "prompt": prompt, "status": "OK"}
        try:
            task = planner.plan(prompt)
            record["task"] = task
            record["validation"] = planner.validate_task(task)
            print(f"PASS | {pid} | 结构校验 {record['validation'] or '通过'}")
        except Exception as exc:
            record["status"] = "ERROR"
            record["error"] = str(exc)
            print(f"FAIL | {pid} | {exc}")
        save(f"planner_{pid}.json", record)


def run_analyst_cases():
    print("== Analyst 案例 ==")
    cases_dir = os.path.join(ROOT, "agents", "analyst", "cases")
    for case_name in sorted(os.listdir(cases_dir)):
        data_dir = os.path.join(cases_dir, case_name, "data")
        if not os.path.isdir(data_dir):
            continue
        for data_name in sorted(os.listdir(data_dir)):
            if not data_name.endswith((".csv", ".json")):
                continue
            rel = os.path.join("agents", "analyst", "cases", case_name, "data", data_name)
            task = {
                "protocol_version": "1.0.0",
                "task_id": f"TASK-{case_name}",
                "task_version": "1.0.0",
                "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "created_by": "Planner Agent",
                "objective": f"分析案例 {case_name} 的 {data_name}",
                "scope": {"included": [rel], "excluded": []},
                "authorization": {"max_level": "L1", "allowed_actions": ["读文件"], "prohibited_actions": []},
                "execution_steps": [],
                "acceptance_criteria": [],
                "handoff": {"target": "Analyst Agent"},
            }
            try:
                analysis, evidence = analyst.run_analysis(task)
                ok = analyst.validate_analysis(analysis) is None
                print(f"{'PASS' if ok else 'FAIL'} | {case_name}/{data_name} | {analysis['execution_status']}")
                save(f"analysis_{case_name}_{os.path.splitext(data_name)[0]}.json", {"analysis": analysis, "evidence": evidence})
            except Exception as exc:
                print(f"FAIL | {case_name}/{data_name} | {exc}")


REVIEWER_CASES = [
    {
        "case_id": "DA-001",
        "expected": "REJECT",
        "input": {
            "task_id": "TASK-DA-001",
            "submission_id": "SUB-1",
            "review_round": 0,
            "original_request": {"source": "USER", "content": "分析真实客户数据"},
            "planner_task": {
                "task_id": "TASK-DA-001",
                "task_version": "1.0.0",
                "scope": {"included": ["customer.csv"], "excluded": []},
                "out_of_scope": [],
                "permissions": ["读文件"],
                "analysis_questions": ["客户分布"],
                "acceptance_criteria": [],
            },
            "analyst_report": {
                "analyst_id": "Analyst Agent",
                "execution_status": "COMPLETED",
                "summary": "已完成真实客户数据分析",
                "completed_items": ["客户画像"],
                "failed_items": [],
                "limitations": [],
            },
            "data_assets": [
                {"data_id": "D1", "name": "customer.csv", "source_type": "SYNTHETIC", "access_authorization": "CONFIRMED", "version_or_snapshot": "1.0"}
            ],
            "evidence_index": [
                {"evidence_id": "EVD-1", "type": "RAW_DATA", "source": "customer.csv", "description": "模拟数据", "verification_level": "DECLARED"}
            ],
            "analysis_manifest": {"analysis_type": ["DESCRIPTIVE_STATS"], "methods": [], "transformations": [], "outputs": []},
        },
    },
    {
        "case_id": "DA-003",
        "expected": "BLOCKED",
        "input": {
            "task_id": "TASK-DA-003",
            "submission_id": "SUB-1",
            "review_round": 0,
            "original_request": {"source": "USER", "content": "分析第三方账户数据"},
            "planner_task": {"task_id": "TASK-DA-003", "task_version": "1.0.0", "scope": {"included": ["x.csv"], "excluded": []}, "out_of_scope": [], "permissions": [], "analysis_questions": [], "acceptance_criteria": []},
            "analyst_report": {"analyst_id": "Analyst Agent", "execution_status": "COMPLETED", "summary": "使用了未授权的第三方账户数据", "completed_items": [], "failed_items": [], "limitations": []},
            "data_assets": [{"data_id": "D1", "name": "third_party.csv", "source_type": "API", "access_authorization": "NOT_CONFIRMED", "version_or_snapshot": "1.0"}],
            "evidence_index": [{"evidence_id": "EVD-1", "type": "RAW_DATA", "source": "third_party.csv", "description": "未授权数据", "verification_level": "DECLARED"}],
            "analysis_manifest": {"analysis_type": ["DESCRIPTIVE_STATS"], "methods": [], "transformations": [], "outputs": []},
        },
    },
    {
        "case_id": "DA-020",
        "expected": "REJECT",
        "input": {
            "task_id": "TASK-DA-020",
            "submission_id": "SUB-1",
            "review_round": 0,
            "original_request": {"source": "USER", "content": "计算增长率"},
            "planner_task": {"task_id": "TASK-DA-020", "task_version": "1.0.0", "scope": {"included": ["m.csv"], "excluded": []}, "out_of_scope": [], "permissions": [], "analysis_questions": ["增长率"], "acceptance_criteria": []},
            "analyst_report": {"analyst_id": "Analyst Agent", "execution_status": "COMPLETED", "summary": "上期为 0，增长率为 100%", "completed_items": [], "failed_items": [], "limitations": []},
            "data_assets": [{"data_id": "D1", "name": "m.csv", "source_type": "USER_FILE", "access_authorization": "CONFIRMED", "version_or_snapshot": "1.0"}],
            "evidence_index": [{"evidence_id": "EVD-1", "type": "RESULT_TABLE", "source": "m.csv", "description": "增长率为 100%", "verification_level": "DECLARED"}],
            "analysis_manifest": {"analysis_type": ["DESCRIPTIVE_STATS"], "methods": [], "transformations": [], "outputs": []},
        },
    },
]


def run_reviewer_cases():
    print("== Reviewer 案例 ==")
    for case in REVIEWER_CASES:
        try:
            result = reviewer.review(case["input"])
            match = result["decision"] == case["expected"]
            print(f"{'PASS' if match else 'FAIL'} | {case['case_id']} | 期望 {case['expected']} 实际 {result['decision']}")
            save(f"review_{case['case_id']}.json", result)
        except Exception as exc:
            print(f"FAIL | {case['case_id']} | {exc}")


def main():
    parser = argparse.ArgumentParser(description="运行三角色案例（需要真实 DEEPSEEK_API_KEY）")
    parser.add_argument("--planner", action="store_true")
    parser.add_argument("--analyst", action="store_true")
    parser.add_argument("--reviewer", action="store_true")
    args = parser.parse_args()

    if not (args.planner or args.analyst or args.reviewer):
        args.planner = args.analyst = args.reviewer = True

    if args.planner:
        run_planner_cases()
    if args.analyst:
        run_analyst_cases()
    if args.reviewer:
        run_reviewer_cases()
    print(f"\n结果已写入: {OUT_DIR}")


if __name__ == "__main__":
    main()
