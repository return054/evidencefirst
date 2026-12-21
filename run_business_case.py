import argparse
import datetime
import json
import os
import sys

import business_analyst
import orchestrator
from agents.planner import planner
from agents.reviewer import reviewer

ROOT = os.path.dirname(os.path.abspath(__file__))
QUESTION = "2026年11月净销售额是多少？环比10月增长多少？哪些数据质量问题会影响这个结论？"
CASE_DIRS = {
    "small": os.path.join(ROOT, "samples", "business_case"),
    "large": os.path.join(ROOT, "samples", "large_case"),
}


def read_rules(case_dir=None):
    case_dir = case_dir or CASE_DIRS["small"]
    path = os.path.join(case_dir, "business_rules.md")
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def save_run(task, analysis, evidence, review, trace, label):
    out_dir = os.path.join(ROOT, "workspace", "runs")
    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    report = business_analyst.build_decision_report(analysis, review)
    report_path = os.path.join(out_dir, f"decision_report_{stamp}.md")
    with open(report_path, "w", encoding="utf-8") as fh:
        fh.write(report)
    with open(os.path.join(out_dir, f"business_case_{stamp}.json"), "w", encoding="utf-8") as fh:
        json.dump({"task": task, "analysis": analysis, "evidence": evidence, "review": review, "trace": trace, "label": label}, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, f"business_case_{stamp}.trace.jsonl"), "w", encoding="utf-8") as fh:
        for entry in trace:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return report_path, report


def run_correct(task, question, case_dir=None):
    analysis, evidence = business_analyst.analyze(naive=False, case_dir=case_dir)
    review_input = orchestrator.build_review_input(task, analysis, evidence, question, 0)
    review = reviewer.review(review_input)
    trace = [
        {"step": "PLANNER_TASK", "task": task},
        {"step": "ANALYST_ANALYSIS", "analysis": analysis, "evidence": evidence},
        {"step": "REVIEWER_REVIEW", "review": review},
    ]
    return analysis, evidence, review, trace


def run_naive_demo(task, question, case_dir=None):
    print("[演示] 故障注入模式：第一轮故意不执行 order_id 去重")
    analysis1, evidence1 = business_analyst.analyze(naive=True, case_dir=case_dir)
    review_input1 = orchestrator.build_review_input(task, analysis1, evidence1, question, 0)
    review1 = reviewer.review(review_input1)
    print(f"      第一轮裁决：{review1['decision']}")

    trace = [
        {"step": "PLANNER_TASK", "task": task},
        {"step": "ANALYST_NAIVE", "analysis": analysis1, "evidence": evidence1},
        {"step": "REVIEWER_REVIEW", "review": review1},
    ]
    if review1["decision"] != "REJECT":
        return analysis1, evidence1, review1, trace

    print("[演示] Analyst 按 Review 意见修正：启用 order_id 去重")
    analysis2, evidence2 = business_analyst.analyze(naive=False, case_dir=case_dir)
    review_input2 = orchestrator.build_review_input(task, analysis2, evidence2, question, 1)
    review2 = reviewer.review(review_input2)
    print(f"      第二轮裁决：{review2['decision']}")
    trace += [
        {"step": "ANALYST_REWORK", "analysis": analysis2, "evidence": evidence2},
        {"step": "REVIEWER_REVIEW", "review": review2},
    ]
    return analysis2, evidence2, review2, trace


def main():
    parser = argparse.ArgumentParser(description="EvidenceFirst 业务案例运行")
    parser.add_argument("--naive-demo", action="store_true", help="注入未去重错误，演示 Reviewer 打回与返工闭环（仅用于演示）")
    parser.add_argument("--case", choices=sorted(CASE_DIRS), default="small", help="业务案例规模（small=小型演示，large=大规模脏数据）")
    args = parser.parse_args()

    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("[错误] 缺少 DEEPSEEK_API_KEY")
        sys.exit(1)

    case_dir = CASE_DIRS[args.case]
    print("[1/3] Planner 规划口径与任务书")
    task = planner.plan(QUESTION, context=read_rules(case_dir))

    if args.naive_demo:
        analysis, evidence, review, trace = run_naive_demo(task, QUESTION, case_dir)
        label = f"{args.case}-fault-injection-demo"
    else:
        print("[2/3] Analyst 按确认口径计算")
        analysis, evidence, review, trace = run_correct(task, QUESTION, case_dir)
        label = f"{args.case}-standard-run"

    print(f"[3/3] Reviewer 最终裁决：{review['decision']}")
    report_path, report = save_run(task, analysis, evidence, review, trace, label)
    print("\n" + "=" * 60)
    print(report)
    print(f"[落盘] 决策报告：{report_path}")


if __name__ == "__main__":
    main()
