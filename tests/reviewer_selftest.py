import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import llm
from agents.reviewer import reviewer

REVIEWER_OUT = {
    "protocol_version": "3.0.0",
    "task_id": "TASK-20261222-0001",
    "submission_id": "SUB-1",
    "reviewer": "Reviewer Agent",
    "review_round": 0,
    "verdict": "RETURN",
    "overall_status": "NEEDS_REVISION",
    "input_completeness": "COMPLETE",
    "analysis_modes": ["DESCRIPTIVE_STATS"],
    "requirement_checks": [
        {"requirement_id": "REQ-1", "status": "PARTIALLY_VERIFIED", "mandatory": True, "evidence_ids": ["EVD-001"], "reason": "缺复核"}
    ],
    "data_quality_checks": [],
    "transformation_checks": [],
    "statistical_checks": [],
    "visualization_checks": [],
    "conclusion_checks": [],
    "reproducibility_checks": [],
    "security_checks": [],
    "evidence_checks": [
        {"evidence_id": "EVD-001", "status": "VERIFIED", "reliability": "HIGH", "verification_level": "INDEPENDENTLY_VERIFIED", "reason": "ok"}
    ],
    "findings": [
        {
            "finding_id": "FIND-1",
            "category": "DATA_QUALITY",
            "severity": "P1",
            "status": "OPEN",
            "owner": "ANALYST",
            "description": "关键字段缺失未披露",
            "impact": "影响结论可信度",
            "evidence_ids": ["EVD-001"],
            "required_action": "补充缺失披露",
            "verification_method": "复核报告",
        }
    ],
    "risk_assessment": {
        "data_quality_risk": "HIGH",
        "statistical_validity_risk": "MEDIUM",
        "privacy_risk": "LOW",
        "scope_violation": False,
        "unresolved_p0_p1": 1,
        "overall_risk": "HIGH",
    },
    "repair": {"allowed": True, "rounds_used": 0, "max_rounds": 2, "instructions": ["补充缺失披露"]},
    "release_conditions": [],
    "limitations": [],
    "review_summary": "需要补充缺失披露后重新提交",
    "final_authorization": False,
}


class MockLLM(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _read(self):
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length).decode("utf-8") if length else ""

    def do_POST(self):
        body = json.loads(self._read() or "{}")
        content = json.dumps(REVIEWER_OUT, ensure_ascii=False)
        data = {
            "id": "cmpl-r",
            "object": "chat.completion",
            "model": body.get("model", "deepseek-chat"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockLLM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["DEEPSEEK_API_KEY"] = "sk-selftest"
    os.environ["DEEPSEEK_BASE_URL"] = f"http://127.0.0.1:{server.server_address[1]}"
    review_input = {
        "task_id": "TASK-20261222-0001",
        "submission_id": "SUB-1",
        "review_round": 0,
        "planner_task": {"task_id": "TASK-20261222-0001", "task_version": "1.0.0"},
    }
    try:
        result = reviewer.review(review_input)
        ok1 = reviewer.validate_review(result) is None
        ok2 = result["decision"] == "REJECT"
        ok3 = result["findings"][0]["severity"] == "S1"
        print(("PASS" if ok1 else "FAIL") + " | REVIEW 结构合规")
        print(("PASS" if ok2 else "FAIL") + " | RETURN 映射为 REJECT")
        print(("PASS" if ok3 else "FAIL") + " | P1 映射为 S1")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
