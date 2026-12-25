import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import orchestrator

VALID_TASK = {
    "protocol_version": "1.0.0",
    "task_id": "TASK-20261222-0001",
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
            "objective": "读取销售数据",
            "authorization_level": "L1",
            "required_evidence": ["E1"],
            "acceptance_criteria": [
                {"criterion_id": "AC-001-01", "description": "数据可读", "requirement_level": "MUST", "verification_method": "检查文件", "pass_condition": "记录数大于0"}
            ],
            "initial_status": "NOT_STARTED",
        }
    ],
    "acceptance_criteria": [
        {"criterion_id": "AC-001", "description": "完成分析", "requirement_level": "MUST", "verification_method": "Reviewer 复核", "pass_condition": "证据齐全"}
    ],
    "handoff": {"target": "Analyst Agent"},
}

REJECT = {
    "protocol_version": "3.0.0",
    "task_id": "TASK-20261222-0001",
    "submission_id": "SUB-1",
    "reviewer": "Reviewer Agent",
    "review_round": 0,
    "verdict": "RETURN",
    "overall_status": "NEEDS_REVISION",
    "input_completeness": "COMPLETE",
    "analysis_modes": ["DESCRIPTIVE_STATS"],
    "requirement_checks": [{"requirement_id": "REQ-1", "status": "PARTIALLY_VERIFIED", "mandatory": True, "evidence_ids": ["EVD-001"], "reason": "缺复核"}],
    "data_quality_checks": [],
    "transformation_checks": [],
    "statistical_checks": [],
    "visualization_checks": [],
    "conclusion_checks": [],
    "reproducibility_checks": [],
    "security_checks": [],
    "evidence_checks": [{"evidence_id": "EVD-001", "status": "VERIFIED", "reliability": "HIGH", "verification_level": "INDEPENDENTLY_VERIFIED", "reason": "ok"}],
    "findings": [{"finding_id": "FIND-1", "category": "DATA_QUALITY", "severity": "P1", "status": "OPEN", "owner": "ANALYST", "description": "关键字段缺失未披露", "impact": "影响结论", "evidence_ids": ["EVD-001"], "required_action": "补充披露", "verification_method": "复核"}],
    "risk_assessment": {"data_quality_risk": "HIGH", "statistical_validity_risk": "MEDIUM", "privacy_risk": "LOW", "scope_violation": False, "unresolved_p0_p1": 1, "overall_risk": "HIGH"},
    "repair": {"allowed": True, "rounds_used": 0, "max_rounds": 2, "instructions": ["补充缺失披露"]},
    "release_conditions": [],
    "limitations": [],
    "review_summary": "需要补充缺失披露",
    "final_authorization": False,
}

PASS = dict(REJECT)
PASS.update({
    "submission_id": "SUB-2",
    "review_round": 1,
    "verdict": "PASS",
    "overall_status": "APPROVED",
    "findings": [],
    "risk_assessment": {"data_quality_risk": "LOW", "statistical_validity_risk": "LOW", "privacy_risk": "LOW", "scope_violation": False, "unresolved_p0_p1": 0, "overall_risk": "LOW"},
    "repair": {"allowed": False, "rounds_used": 1, "max_rounds": 2, "instructions": []},
    "review_summary": "分析通过，结论有证据支持",
    "final_authorization": True,
})


class MockLLM(BaseHTTPRequestHandler):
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
            MockLLM.reviewer_calls += 1
            content = json.dumps(REJECT if MockLLM.reviewer_calls == 1 else PASS, ensure_ascii=False)
        else:
            content = json.dumps(VALID_TASK, ensure_ascii=False)
        data = {
            "id": "cmpl-o",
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
    try:
        result = orchestrator.run("分析销售数据")
        steps = [t["step"] for t in result["trace"]]
        ok1 = result["review"]["decision"] == "PASS"
        ok2 = steps.count("REVIEWER_REVIEW") == 2
        ok3 = len(result["evidence"]) >= 1 and result["analysis"]["execution_status"] == "COMPLETED"
        print(("PASS" if ok1 else "FAIL") + " | 返工后最终 PASS")
        print(("PASS" if ok2 else "FAIL") + " | 两轮复核 Trace 记录")
        print(("PASS" if ok3 else "FAIL") + " | Analyst 执行并产出证据")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
