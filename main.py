import os
import sys

import agent


def banner():
    print("=" * 56)
    print("Future AGI Hacks - 基础 Agent")
    print(f"模型: {agent.DEEPSEEK_MODEL}")
    print("功能: 输入 / 规划 / 工具 / 记忆 / 执行 / 自检 / 输出")
    print("=" * 56)


def main():
    banner()
    if not os.environ.get("DEEPSEEK_API_KEY"):
        print("[错误] 缺少 DEEPSEEK_API_KEY")
        print('  PowerShell 设置: $env:DEEPSEEK_API_KEY = "sk-..."')
        sys.exit(1)

    multi = "--multi" in sys.argv[1:]
    messages = agent.load_context()
    if messages:
        print(f"[记忆] 已恢复上次对话，共 {len(messages)} 条。")
    if multi:
        print("[模式] 多 Agent 协作：规划 -> 分析 -> 复核")

    # 支持一次性输入：python main.py --input "问题"
    one_shot = None
    args = sys.argv[1:]
    for i, arg in enumerate(args):
        if arg in ("--input", "-i") and i + 1 < len(args):
            one_shot = args[i + 1]
        elif arg.startswith("--input="):
            one_shot = arg.split("=", 1)[1]

    if one_shot:
        if multi:
            import multi_agent

            answer = multi_agent.run_multi_agent(
                one_shot, lambda text, tag=None: print(text, end="")
            )
            print("\n\n[最终回答]\n" + answer)
            return
        messages.append({"role": "user", "content": one_shot})
        print(f"\n[你] {one_shot}\n")
        try:
            answer = agent.run_agent(messages, lambda text, tag=None: print(text, end=""))
            print("\n\n[助手]\n" + answer)
        except Exception as exc:
            print(f"\n[错误] {exc}")
        return

    print("输入问题回车发送；/memory 看长期记忆；/new 清空对话；exit 退出。")
    history = []
    while True:
        try:
            text = input("\n[你] ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[退出]")
            break
        if not text:
            continue
        if text in ("exit", "quit"):
            print("[退出] 对话已保存。")
            break
        if text in ("/new", "new"):
            messages = []
            agent.save_context(messages)
            print("[新会话] 已清空对话上下文。")
            continue
        if text in ("/memory", "memory"):
            memory = agent.load_memory()
            notes = memory.get("notes", {})
            print("\n".join(notes.keys()) if notes else "(暂无长期记忆)")
            continue
        if multi:
            import multi_agent

            context = (
                "历史对话：\n"
                + "\n".join(history)
                + "\n\n当前请求："
                + text
                if history
                else text
            )
            print()
            try:
                answer = multi_agent.run_multi_agent(
                    context, lambda t, tag=None: print(t, end="")
                )
                print("\n\n[最终回答]\n" + answer)
                history.append("用户：" + text)
                history.append("助手：" + answer)
                history = history[-12:]
            except Exception as exc:
                print(f"\n[错误] {exc}")
            continue
        messages.append({"role": "user", "content": text})
        print()
        try:
            answer = agent.run_agent(messages, lambda t, tag=None: print(t, end=""))
            print("\n\n[助手]\n" + answer)
        except Exception as exc:
            print(f"\n[错误] {exc}")


if __name__ == "__main__":
    main()
