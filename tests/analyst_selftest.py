import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agents.analyst import analyst


def main():
    task = {
        "protocol_version": "1.0.0",
        "task_id": "TASK-20261222-0001",
        "task_version": "1.0.0",
        "created_at": "2026-12-22T09:00:00+09:00",
        "created_by": "Planner Agent",
        "objective": "分析销售数据",
        "scope": {
            "included": ["agents/analyst/cases/DA-001-sales/data/sales_sample.csv"],
            "excluded": [],
        },
        "authorization": {"max_level": "L1", "allowed_actions": ["读文件"], "prohibited_actions": []},
        "execution_steps": [],
        "acceptance_criteria": [],
        "handoff": {"target": "Analyst Agent"},
    }

    analysis, evidence = analyst.run_analysis(task)
    ok1 = analyst.validate_analysis(analysis) is None
    ok2 = analysis["execution_status"] == "COMPLETED"
    ok3 = len(evidence) == 1 and evidence[0]["verification_status"] == "VERIFIED"
    ok4 = any("数据画像" in f["title"] for f in analysis["findings"])
    print(("PASS" if ok1 else "FAIL") + " | ANALYSIS 结构合规")
    print(("PASS" if ok2 else "FAIL") + " | 执行状态 COMPLETED")
    print(("PASS" if ok3 else "FAIL") + " | 生成 EVIDENCE（VERIFIED）")
    print(("PASS" if ok4 else "FAIL") + " | findings 含数据画像")


if __name__ == "__main__":
    main()
