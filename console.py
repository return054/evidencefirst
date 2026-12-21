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
import threading

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse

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

app = FastAPI(title="EvidenceFirst Console", version="1.0.0")


def _read_rules(case_dir):
    path = os.path.join(case_dir, "business_rules.md")
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _looks_like_business_case(question):
    low = question.lower()
    return "净销售额" in question or "net sales" in low or "net_sales" in low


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


def _event_source(question, case, naive):
    q = queue.Queue()

    def runner():
        case_dir = CASE_DIRS.get(case, CASE_DIRS["small"])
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


@app.get("/", response_class=HTMLResponse)
@app.get("/console", response_class=HTMLResponse)
def console():
    with open(HTML_PATH, "r", encoding="utf-8") as fh:
        return HTMLResponse(fh.read())


@app.get("/api/stream")
def stream(question: str, case: str = "small", naive: int = 0):
    return _event_source(question, case, bool(naive))
