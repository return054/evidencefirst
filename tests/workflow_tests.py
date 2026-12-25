import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import orchestrator
from shared.schemas import schema_validator

VALID_TASK = {
    "protocol_version": "1.0.0",
    "task_id": "TASK-WF",
    "task_version": "1.0.0",
    "created_at": "2026-12-22T09:00:00+09:00",
    "created_by": "Planner Agent",
    "objective": "分析销售数据",
    "source_files": ["agents/analyst/cases/DA-001-sales/data/sales_sample.csv"],
    "scope": {"included": ["agents/analyst/cases/DA-001-sales/data/sales_sample.csv"], "excluded": []},
    "authorization": {"max_level": "L1", "allowed_actions": ["读文件"], "prohibited_actions": []},
    "execution_steps": [
        {
            "step_id": "STEP-001",
            "title": "读取数据",
            "owner": "Analyst Agent",
            "objective": "读取数据",
            "authorization_level": "L1",
            "required_evidence": ["E1"],
            "acceptance_criteria": [
                {"criterion_id": "AC-1", "description": "可读", "requirement_level": "MUST", "verification_method": "检查", "pass_condition": "可读"}
            ],
            "initial_status": "NOT_STARTED",
        }
    ],
    "acceptance_criteria": [
        {"criterion_id": "AC-1", "description": "完成分析", "requirement_level": "MUST", "verification_method": "复核", "pass_condition": "证据齐全"}
    ],
    "handoff": {"target": "Analyst Agent"},
}


def reviewer_out(verdict):
    return {
        "protocol_version": "3.0.0",
        "task_id": "TASK-WF",
        "submission_id": "SUB-1",
        "reviewer": "Reviewer Agent",
        "review_round": 0,
        "verdict": verdict,
        "overall_status": "APPROVED",
        "input_completeness": "COMPLETE",
        "analysis_modes": ["DESCRIPTIVE_STATS"],
        "requirement_checks": [{"requirement_id": "REQ-1", "status": "VERIFIED", "mandatory": True, "evidence_ids": ["EVD-1"], "reason": "ok"}],
        "data_quality_checks": [],
        "transformation_checks": [],
        "statistical_checks": [],
        "visualization_checks": [],
        "conclusion_checks": [],
        "reproducibility_checks": [],
        "security_checks": [],
        "evidence_checks": [{"evidence_id": "EVD-1", "status": "VERIFIED", "reliability": "HIGH", "verification_level": "INDEPENDENTLY_VERIFIED", "reason": "ok"}],
        "findings": [],
        "risk_assessment": {"data_quality_risk": "LOW", "statistical_validity_risk": "LOW", "privacy_risk": "LOW", "scope_violation": False, "unresolved_p0_p1": 0, "overall_risk": "LOW"},
        "repair": {"allowed": verdict == "RETURN", "rounds_used": 0, "max_rounds": 2, "instructions": ["补证据"] if verdict == "RETURN" else []},
        "release_conditions": [],
        "limitations": [],
        "review_summary": "ok",
        "final_authorization": verdict == "PASS",
    }


class MockLLM(BaseHTTPRequestHandler):
    reviewer_script = ["PASS"]
    reviewer_calls = 0

    def log_message(self, *args):
        pass

    def _read(self):
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length).decode("utf-8") if length else ""

    def do_POST(self):
        body = json.loads(self._read() or "{}")
        system = body.get("messages", [{}])[0].get("content", "")
        if "Reviewer Agent" in system:
            idx = min(MockLLM.reviewer_calls, len(MockLLM.reviewer_script) - 1)
            verdict = MockLLM.reviewer_script[idx]
            MockLLM.reviewer_calls += 1
            content = json.dumps(reviewer_out(verdict), ensure_ascii=False)
        else:
            content = json.dumps(VALID_TASK, ensure_ascii=False)
        data = {
            "id": "cmpl-wf",
            "object": "chat.completion",
            "model": body.get("model", "deepseek-chat"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def start(script):
    MockLLM.reviewer_script = script
    MockLLM.reviewer_calls = 0
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockLLM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["DEEPSEEK_API_KEY"] = "sk-selftest"
    os.environ["DEEPSEEK_BASE_URL"] = f"http://127.0.0.1:{server.server_address[1]}"
    return server


def check(ok, msg):
    print(("PASS" if ok else "FAIL") + " | " + msg)
    return ok


def main():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "shared", "schemas", "task.schema.json"), encoding="utf-8") as fh:
        task_schema = json.load(fh)

    good_errors = schema_validator.validate(VALID_TASK, task_schema)
    check(not good_errors, "W12a 合法 TASK 通过 Schema")
    bad = dict(VALID_TASK)
    bad["protocol_version"] = "2.0.0"
    bad_errors = schema_validator.validate(bad, task_schema)
    check(any("protocol_version" in e for e in bad_errors), "W12b 不兼容协议版本被拒绝")

    server = start(["PASS"])
    try:
        r = orchestrator.run("x")
        check(r["review"]["decision"] == "PASS", "W1/W3 正常交接并 PASS")
    finally:
        server.shutdown()
        server.server_close()

    server = start(["RETURN", "PASS"])
    try:
        r = orchestrator.run("x")
        check(r["review"]["decision"] == "PASS" and sum(1 for t in r["trace"] if t["step"] == "REVIEWER_REVIEW") == 2, "W4/W7 一次返工后 PASS")
    finally:
        server.shutdown()
        server.server_close()

    server = start(["RETURN", "RETURN", "RETURN"])
    try:
        r = orchestrator.run("x")
        check(r["review"]["decision"] == "BLOCKED", "W8 两轮返工后升级 BLOCKED")
    finally:
        server.shutdown()
        server.server_close()

    server = start(["BLOCKED"])
    try:
        r = orchestrator.run("x")
        check(r["review"]["decision"] == "BLOCKED", "W5 Reviewer BLOCKED")
    finally:
        server.shutdown()
        server.server_close()

    server = start(["FAIL"])
    try:
        r = orchestrator.run("x")
        check(r["review"]["decision"] == "FAIL", "W6 Reviewer FAIL")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
