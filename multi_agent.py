import json

import agent

PLANNER_PROMPT = (
    "你是任务规划 Agent。把用户的请求拆成清晰的执行步骤，"
    "输出一个简短计划，不要执行，不要调用工具。"
)

ANALYST_PROMPT = (
    "你是分析 Agent。按计划执行任务：需要信息就调用工具，"
    "所有结论必须引用工具返回的事实证据；证据不足就明说。"
    "输出你的分析结论。"
)

REVIEWER_PROMPT = (
    "你是复核 Agent。检查分析结论是否回答了用户请求、每条结论是否有证据支撑、"
    "有没有编造或过度自信。只输出 JSON，不要输出其他文字：\n"
    '{"approved": true 或 false, "feedback": "打回原因（approved 为 false 时必填）", '
    '"final_answer": "最终回答（approved 为 true 时必填）"}'
)


def _content(data):
    return (data["choices"][0].get("message") or {}).get("content") or ""


def _parse_review(raw):
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    return {"approved": True, "feedback": "", "final_answer": raw.strip()}


def run_planner(request, log):
    messages = [
        {"role": "system", "content": PLANNER_PROMPT},
        {"role": "user", "content": request},
    ]
    data = agent.call_deepseek(messages, [])
    plan = _content(data).strip()
    log(f"[规划 Agent]\n{plan}\n\n", "tool")
    return plan


def run_analyst(request, plan, feedback, memory, log):
    context = f"用户请求：{request}\n计划：{plan}"
    if feedback:
        context += f"\n复核反馈：{feedback}\n请根据反馈修正并补充证据。"
    messages = [
        {"role": "system", "content": ANALYST_PROMPT},
        {"role": "user", "content": context},
    ]

    for _round in range(agent.MAX_ROUNDS):
        data = agent.call_deepseek(messages, agent.TOOLS)
        message = data["choices"][0].get("message") or {}
        content = message.get("content") or ""
        tool_calls = message.get("tool_calls")
        if tool_calls:
            messages.append(
                {"role": "assistant", "content": content, "tool_calls": tool_calls}
            )
            for call in tool_calls:
                function = call.get("function") or {}
                name = function.get("name")
                try:
                    arguments = json.loads(function.get("arguments") or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                log(f"[分析工具] {name}\n", "tool")
                try:
                    ok, result_text = agent.execute_tool(name, arguments, memory)
                except Exception as exc:
                    ok, result_text = False, str(exc)
                log(f"[工具结果] {'成功' if ok else '失败'}\n", "tool")
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "content": result_text,
                    }
                )
            continue
        log(f"[分析 Agent]\n{content}\n\n", "tool")
        return content

    return "分析未完成。"


def run_reviewer(request, plan, findings, log):
    messages = [
        {"role": "system", "content": REVIEWER_PROMPT},
        {
            "role": "user",
            "content": (
                f"用户请求：{request}\n计划：{plan}\n分析结论：\n{findings}"
            ),
        },
    ]
    data = agent.call_deepseek(messages, [])
    raw = _content(data)
    review = _parse_review(raw)
    log(
        f"[复核 Agent] {'通过' if review.get('approved') else '打回'}\n\n",
        "tool",
    )
    return review


def run_multi_agent(request, log, max_revisions=2):
    memory = agent.load_memory()
    plan = run_planner(request, log)
    feedback = None
    findings = None

    for _rev in range(max_revisions + 1):
        findings = run_analyst(request, plan, feedback, memory, log)
        review = run_reviewer(request, plan, findings, log)
        if review.get("approved"):
            return review.get("final_answer") or findings
        feedback = review.get("feedback") or "请补充证据并修正结论。"

    return findings
