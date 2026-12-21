import os
import sys

import orchestrator

DEFAULT_QUESTION = "分析 agents/analyst/cases/DA-001-sales/data/sales_sample.csv，告诉我总销售额和分产品情况"


def main():
    question = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else DEFAULT_QUESTION
    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("[错误] 缺少 DEEPSEEK_API_KEY，请先设置后再运行。")
        sys.exit(1)
    result = orchestrator.run(
        question,
        log=lambda text, tag=None: print(text, end=""),
        persist=True,
    )
    print("\n===== 最终回答 =====")
    print(result["final_answer"])


if __name__ == "__main__":
    main()
