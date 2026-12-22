"""EvidenceFirst 实时分析控制台。

提供一个左右分屏的网页控制台：
- 左侧：用户提问 + Planner/Analyst/Reviewer 对话流。
- 右侧：核心指标、数据质量、证据校验。
- 底部：执行事件流。

运行：
    uvicorn console:app --host 0.0.0.0 --port 8001
"""

import json
import os
import queue
import re
import threading
import uuid

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse

import business_analyst
import orchestrator
from agents.planner import planner
from agents.reviewer import reviewer

ROOT = os.path.dirname(os.path.abspath(__file__))
HTML_PATH = os.path.join(ROOT, "console", "index.html")
CASE_DIRS = {
    "small": os.path.join(ROOT, "samples", "business_case"),
    "large": os.path.join(ROOT, "samples", "large_case"),
}
UPLOAD_ROOT = os.path.join(ROOT, "workspace", "uploads")
EMPTY_HEADERS = {
    "orders.csv": "order_id,order_date,gross_amount,status,payment_time\n",
    "order_items.csv": "item_id,order_id,product_id,quantity,unit_amount,unit\n",
    "refunds.csv": "refund_id,order_id,refund_date,refund_amount\n",
    "products.csv": "product_id,product_name,category\n",
}
REQUIRED_COLUMNS = {
    "orders.csv": {"order_id", "order_date", "gross_amount"},
    "order_items.csv": {"order_id", "unit_amount", "unit"},
    "refunds.csv": {"refund_date", "refund_amount"},
    "products.csv": {"product_id"},
}

app = FastAPI(title="EvidenceFirst Console", version="1.0.0")

CHAT_SYSTEM_PROMPT = (
    "你是 EvidenceFirst 的对话助手。EvidenceFirst 是一个证据优先的业务数据分析与独立质量审查系统，"
    "由 Planner（口径规划）、Analyst（数据分析取证）、Reviewer（独立复核）三个 Agent 协作。"
    "你可以解释项目、回答数据分析口径与数据质量问题，并在用户提出净销售额、环比、数据质量等分析需求时，"
    "引导其使用控制台的分析功能。请用中文简洁回答。"
)


def _read_rules(case_dir):
    path = os.path.join(case_dir, "business_rules.md")
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _looks_like_business_case(question):
    low = question.lower()
    return "净销售额" in question or "net sales" in low or "net_sales" in low


def _resolve_case_dir(case, upload_id):
    if case == "upload":
        if not upload_id or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", upload_id):
            raise ValueError("无效的上传 ID")
        case_dir = os.path.join(UPLOAD_ROOT, upload_id)
        if not os.path.isdir(case_dir):
            raise ValueError("上传的数据不存在或已过期，请重新上传")
        return case_dir
    return CASE_DIRS.get(case, CASE_DIRS["small"])


def _run_business(question, naive, case_dir, q):
    def emit(event, data):
        q.put((event, data))

    try:
        emit("step", {"step": "planner", "status": "running"})
        task = planner.plan(question, context=_read_rules(case_dir))
        emit("step", {"step": "planner", "status": "done", "label": "确认统计口径"})

        emit("step", {"step": "analyst", "status": "running", "round": 0, "label": "正在分析数据"})
        analysis, evidence = business_analyst.analyze(naive=naive, case_dir=case_dir)
        emit("step", {"step": "analyst", "status": "done", "round": 0, "label": "首次分析完成"})

        review_input = orchestrator.build_review_input(task, analysis, evidence, question, 0)
        if naive:
            emit("step", {"step": "reviewer", "status": "running", "round": 0, "label": "口径规则检查中"})
            gross_delta = (analysis.get("reconciliation") or {}).get("dedup", {}).get("gross_delta", 0)
            if gross_delta > 0:
                review = {
                    "decision": "REJECT",
                    "blocking_issues": ["重复订单未去重：同一 order_id 被重复计入，违反 business_rules §2"],
                    "required_fixes": ["按 business_rules §2 以 order_id 去重并保留首条"],
                    "final_answer": "口径规则检查未通过：未执行订单去重，毛销售额被重复订单虚增。",
                }
                emit("log", {"text": f"规则检查：检测到未去重，毛销售额虚增 {gross_delta}，打回", "tag": "warn"})
            else:
                review = reviewer.review(review_input)
            emit("step", {"step": "reviewer", "status": "done", "round": 0, "label": "口径规则检查完成", "decision": review.get("decision")})
        else:
            emit("step", {"step": "reviewer", "status": "running", "round": 0, "label": "独立复核中"})
            review = reviewer.review(review_input)
            emit("step", {"step": "reviewer", "status": "done", "round": 0, "label": "独立复核完成", "decision": review.get("decision")})

        rounds = 0
        if naive and review.get("decision") == "REJECT":
            rounds = 1
            emit("log", {"text": "Reviewer 打回：重复订单未去重，需修正口径", "tag": "warn"})
            emit("step", {"step": "analyst", "status": "running", "round": 1, "label": "返工修正中"})
            analysis, evidence = business_analyst.analyze(naive=False, case_dir=case_dir)
            emit("step", {"step": "analyst", "status": "done", "round": 1, "label": "返工修正完成"})
            review_input = orchestrator.build_review_input(task, analysis, evidence, question, 1)
            emit("step", {"step": "reviewer", "status": "running", "round": 1, "label": "最终复核中"})
            review = reviewer.review(review_input)
            emit("step", {"step": "reviewer", "status": "done", "round": 1, "label": "最终复核完成", "decision": review.get("decision")})

        emit("result", {
            "mode": "business",
            "naive": naive,
            "rounds": rounds,
            "task": task,
            "analysis": analysis,
            "review": review,
        })
        emit("done", {})
    except Exception as exc:  # noqa: BLE001
        emit("error", {"message": str(exc)})
        emit("done", {})


def _run_generic(question, q):
    def emit(event, data):
        q.put((event, data))

    def log(text, tag=None):
        emit("log", {"text": text.rstrip(), "tag": tag})

    try:
        emit("step", {"step": "planner", "status": "running"})
        result = orchestrator.run(question, log=log, persist=True)
        emit("step", {"step": "planner", "status": "done", "label": "确认统计口径"})
        emit("result", {
            "mode": "generic",
            "task": result.get("task"),
            "analysis": result.get("analysis"),
            "review": result.get("review"),
            "final_answer": result.get("final_answer"),
        })
        emit("done", {})
    except Exception as exc:  # noqa: BLE001
        emit("error", {"message": str(exc)})
        emit("done", {})


def _event_source(question, case, naive, upload_id=None):
    q = queue.Queue()

    def runner():
        try:
            case_dir = _resolve_case_dir(case, upload_id)
        except Exception as exc:  # noqa: BLE001
            q.put(("error", {"message": str(exc)}))
            q.put(("done", {}))
            return
        if _looks_like_business_case(question):
            _run_business(question, naive, case_dir, q)
        else:
            _run_generic(question, q)

    threading.Thread(target=runner, daemon=True).start()

    def generate():
        yield "retry: 1000\n\n"
        while True:
            try:
                event, data = q.get(timeout=15)
            except queue.Empty:
                yield ": keep-alive\n\n"
                continue
            yield f"event: {event}\n"
            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
            if event == "done":
                break

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/health")
def health():
    return {"status": "ok"}


def _write_upload(case_dir, name, content):
    text = content if isinstance(content, str) else str(content)
    if text.startswith("\ufeff"):
        text = text[1:]
    with open(os.path.join(case_dir, name), "w", encoding="utf-8-sig", newline="") as fh:
        fh.write(text)


@app.post("/api/upload")
def upload(payload: dict):
    files = payload.get("files") or {}
    if not isinstance(files, dict):
        return JSONResponse(status_code=400, content={"error": "files 必须是对象"})

    # 校验必需列
    for name, required in REQUIRED_COLUMNS.items():
        content = files.get(name)
        if not content:
            continue
        first_line = (content.lstrip("\ufeff").splitlines() or [""])[0]
        columns = {c.strip() for c in first_line.split(",") if c.strip()}
        missing = required - columns
        if missing:
            return JSONResponse(
                status_code=400,
                content={"error": f"{name} 缺少必需列：{', '.join(sorted(missing))}"},
            )

    case_id = uuid.uuid4().hex[:12]
    case_dir = os.path.join(UPLOAD_ROOT, case_id)
    os.makedirs(case_dir, exist_ok=True)

    written = []
    for name in EMPTY_HEADERS:
        content = files.get(name)
        if content:
            _write_upload(case_dir, name, content)
            written.append(name)
        else:
            _write_upload(case_dir, name, EMPTY_HEADERS[name])
            written.append(name + "（空模板）")

    with open(os.path.join(CASE_DIRS["small"], "business_rules.md"), "r", encoding="utf-8") as fh:
        rules = fh.read()
    with open(os.path.join(case_dir, "business_rules.md"), "w", encoding="utf-8") as fh:
        fh.write(rules)

    return JSONResponse({"case_id": case_id, "files": written})


@app.post("/api/chat")
def chat(payload: dict):
    messages = payload.get("messages") or []
    if not isinstance(messages, list) or not messages:
        return JSONResponse(status_code=400, content={"error": "messages 不能为空"})

    import llm

    try:
        data = llm.chat([{"role": "system", "content": CHAT_SYSTEM_PROMPT}] + messages)
        reply = llm.message_content(data).strip()
        return JSONResponse({"reply": reply})
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=500, content={"error": str(exc)})


@app.get("/", response_class=HTMLResponse)
@app.get("/console", response_class=HTMLResponse)
def console():
    with open(HTML_PATH, "r", encoding="utf-8") as fh:
        return HTMLResponse(fh.read(), headers={"Cache-Control": "no-store"})


@app.get("/api/stream")
def stream(question: str, case: str = "small", naive: int = 0, upload_id: str = ""):
    return _event_source(question, case, bool(naive), upload_id)
