import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import llm


class MockLLM(BaseHTTPRequestHandler):
    state = {"calls": 0}

    def log_message(self, *args):
        pass

    def _read(self):
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length).decode("utf-8") if length else ""

    def do_POST(self):
        body = json.loads(self._read() or "{}")
        MockLLM.state["calls"] += 1
        call = MockLLM.state["calls"]
        if call == 1:
            # 第一次 500，验证重试
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"server busy","type":"server_error"}}')
            return

        messages = body.get("messages", [])
        last = messages[-1].get("content", "") if messages else ""
        if "返回JSON" in last:
            content = '```json\n{"ok": true, "answer": 42}\n```'
        else:
            content = '{"ok": true, "answer": 42}'
        data = {
            "id": "cmpl-test",
            "object": "chat.completion",
            "model": body.get("model", "deepseek-chat"),
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
        }
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def start_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockLLM)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def check(ok, message):
    print(("PASS" if ok else "FAIL") + " | " + message)
    return ok


def main():
    server, port = start_server()
    os.environ["DEEPSEEK_API_KEY"] = "sk-selftest"
    os.environ["DEEPSEEK_BASE_URL"] = f"http://127.0.0.1:{port}"
    try:
        parsed = llm.json_chat([{"role": "user", "content": "返回JSON"}], retries=2, timeout=5)
        ok1 = parsed == {"ok": True, "answer": 42}
        check(ok1, "强制 JSON 解析（含代码围栏）")
        check(MockLLM.state["calls"] >= 2, "500 后自动重试")
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
