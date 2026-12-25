import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import llm
from agents.planner import planner

VALID_TASK = {
    "protocol_version": "1.0.0",
    "task_id": "TASK-20261222-0001",
    "task_version": "1.0.0",
    "created_at": "2026-12-22T09:00:00+09:00",
    "created_by": "Planner Agent",
    "objective": "分析销售数据",
    "source_files": ["sales.csv"],
    "scope": {"included": ["sales.csv"], "excluded": []},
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
                {
                    "criterion_id": "AC-001-01",
                    "description": "数据可读",
                    "requirement_level": "MUST",
                    "verification_method": "检查文件",
                    "pass_condition": "记录数大于 0",
                }
            ],
            "initial_status": "NOT_STARTED",
        }
    ],
    "acceptance_criteria": [
        {
            "criterion_id": "AC-001",
            "description": "完成销售分析",
            "requirement_level": "MUST",
            "verification_method": "Reviewer 复核",
            "pass_condition": "证据齐全",
        }
    ],
    "handoff": {"target": "Analyst Agent"},
}


class MockLLM(BaseHTTPRequestHandler):
    calls = 0

    def log_message(self, *args):
        pass

    def _read(self):
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length).decode("utf-8") if length else ""

    def do_POST(self):
        body = json.loads(self._read() or "{}")
        MockLLM.calls += 1
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if MockLLM.calls == 1:
            bad = dict(VALID_TASK)
            bad.pop("objective")
            content = json.dumps(bad, ensure_ascii=False)
        else:
            content = json.dumps(VALID_TASK, ensure_ascii=False)
        data = {
            "id": "cmpl-p",
            "object": "chat.completion",
            "model": body.get("model", "deepseek-chat"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        }
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockLLM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["DEEPSEEK_API_KEY"] = "sk-selftest"
    os.environ["DEEPSEEK_BASE_URL"] = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        task = planner.plan("分析销售数据")
        ok = task["objective"] == "分析销售数据" and planner.validate_task(task) is None
        print(("PASS" if ok else "FAIL") + " | Planner 生成合规 TASK.json")
        print(("PASS" if MockLLM.calls >= 2 else "FAIL") + " | 不合规输出自动修正")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
