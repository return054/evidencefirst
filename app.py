"""Future AGI 可调用的 HTTP 入口。

把三 Agent 工作流包装成 OpenAI 兼容的 ``POST /v1/chat/completions``，
让 Future AGI 通过 Code（GitHub / 文件夹）方式接入本项目。
"""

import json
import os
import time
import traceback
import uuid

from fastapi import FastAPI
from fastapi.responses import JSONResponse, StreamingResponse

import orchestrator

ROOT = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(title="EvidenceFirst Agent", version="1.0.0")

SYSTEM_PROMPT = (
    "你是 EvidenceFirst，一个证据优先的业务数据分析与独立质量审查系统。"
    "对每个问题：先由 Planner 明确统计口径，Analyst 读取数据、检测数据质量问题并计算，"
    "Reviewer 独立复核，最后给出带证据的可信结论。"
)


def _model_name():
    return os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")


def _extract_user_message(payload):
    messages = payload.get("messages") or []
    for message in reversed(messages):
        if message.get("role") != "user":
            continue
        content = message.get("content")
        if isinstance(content, str):
            return content.strip()
        if isinstance(content, list):
            parts = [
                part.get("text", "")
                for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            ]
            if parts:
                return " ".join(parts).strip()
    return ""


def _looks_like_business_case(question):
    low = question.lower()
    return "净销售额" in question or "net sales" in low or "net_sales" in low


def _run_business_case(question):
    """业务案例：走 Planner(带业务规则) -> Analyst(正确计算) -> Reviewer 独立复核。"""
    import run_business_case as business_case
    from agents.planner import planner

    task = planner.plan(question, context=business_case.read_rules())
    analysis, evidence, review, trace = business_case.run_correct(task, question)
    _report_path, report = business_case.save_run(
        task, analysis, evidence, review, trace, "http-standard-run"
    )
    return report


def _run_generic(question):
    result = orchestrator.run(
        question,
        log=lambda text, tag=None: print(text, end=""),
        persist=True,
    )
    return result.get("final_answer") or "未能生成结论，请检查输入或环境配置。"


def _run(question):
    if _looks_like_business_case(question):
        return _run_business_case(question)
    return _run_generic(question)


def _completion(content, *, chunk=False, finish_reason="stop"):
    base = {
        "id": f"chatcmpl-{uuid.uuid4().hex}",
        "object": "chat.completion.chunk" if chunk else "chat.completion",
        "created": int(time.time()),
        "model": _model_name(),
    }
    choice = {
        "index": 0,
        "finish_reason": finish_reason,
    }
    if chunk:
        choice["delta"] = {"role": "assistant", "content": content}
    else:
        choice["message"] = {"role": "assistant", "content": content}
        base["usage"] = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    base["choices"] = [choice]
    return base


def _sse_stream(content):
    yield "data: " + json.dumps(_completion(content, chunk=True), ensure_ascii=False) + "\n\n"
    yield "data: [DONE]\n\n"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/chat/completions")
@app.post("/chat")
def chat_completions(payload: dict):
    stream = bool(payload.get("stream"))
    question = _extract_user_message(payload)
    if not question:
        return JSONResponse(
            status_code=400,
            content={"error": {"message": "messages 中缺少有效的 user 消息", "type": "invalid_request"}},
        )

    try:
        content = _run(question)
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={"error": {"message": str(exc), "type": "agent_error"}},
        )

    if stream:
        return StreamingResponse(_sse_stream(content), media_type="text/event-stream")
    return JSONResponse(_completion(content))
