import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import agent
import multi_agent


class MockDeepSeek(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args):
        pass

    def _read(self):
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length).decode("utf-8") if length else ""

    def do_POST(self):
        if self.path != "/chat/completions":
            self.send_response(404)
            self.end_headers()
            return
        body = json.loads(self._read() or "{}")
        MockDeepSeek.calls.append(body)
        has_tool = any(m.get("role") == "tool" for m in body.get("messages", []))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if not has_tool:
            data = {
                "id": "cmpl-1",
                "object": "chat.completion",
                "model": body.get("model", "deepseek-chat"),
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "save_note",
                                        "arguments": json.dumps(
                                            {"key": "goal", "content": "做完整的基础 Agent"}
                                        ),
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
            }
        else:
            data = {
                "id": "cmpl-2",
                "object": "chat.completion",
                "model": body.get("model", "deepseek-chat"),
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "自检通过"},
                        "finish_reason": "stop",
                    }
                ],
            }
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


class MockMultiDeepSeek(BaseHTTPRequestHandler):
    calls = []

    def log_message(self, *args):
        pass

    def _read(self):
        length = int(self.headers.get("Content-Length", "0"))
        return self.rfile.read(length).decode("utf-8") if length else ""

    def do_POST(self):
        if self.path != "/chat/completions":
            self.send_response(404)
            self.end_headers()
            return
        body = json.loads(self._read() or "{}")
        MockMultiDeepSeek.calls.append(body)
        system = ""
        messages = body.get("messages", [])
        if messages:
            system = messages[0].get("content", "")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()

        if "复核" in system:
            message = {
                "role": "assistant",
                "content": json.dumps(
                    {"approved": True, "feedback": "", "final_answer": "最终结论：发现 3 个错误"},
                    ensure_ascii=False,
                ),
            }
        elif "规划" in system:
            message = {"role": "assistant", "content": "1. 读日志 2. 找错误 3. 复核"}
        else:
            has_tool = any(m.get("role") == "tool" for m in messages)
            if has_tool:
                message = {"role": "assistant", "content": "分析结论：发现 3 个错误，证据见日志行 1。"}
            else:
                message = {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_log",
                            "type": "function",
                            "function": {
                                "name": "read_file",
                                "arguments": json.dumps({"path": "log.txt"}),
                            },
                        }
                    ],
                }

        data = {
            "id": "cmpl-multi",
            "object": "chat.completion",
            "model": body.get("model", "deepseek-chat"),
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
        }
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def start_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockDeepSeek)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def check(ok, message):
    print(("PASS" if ok else "FAIL") + " | " + message)
    return ok


def test_tools():
    memory = {"notes": {}}
    ok = True
    ok &= check(agent.execute_tool("write_file", {"path": "demo.txt", "content": "hello"}, memory)[0], "写文件")
    ok &= check(agent.execute_tool("read_file", {"path": "demo.txt"}, memory)[1] == "hello", "读文件")
    ok &= check(agent.execute_tool("list_dir", {"path": "."}, memory)[0], "列目录")
    ok &= check(agent.execute_tool("save_note", {"key": "k", "content": "v"}, memory)[0], "保存记忆")
    ok &= check(agent.execute_tool("recall_note", {"key": "k"}, memory)[1] == "v", "回忆记忆")
    ok &= check(agent.execute_tool("get_time", {}, memory)[0], "获取时间")
    os.remove(os.path.join(agent.WORKSPACE, "demo.txt"))
    if os.path.exists(agent.MEMORY_FILE):
        os.remove(agent.MEMORY_FILE)
    return ok


def test_agent_loop():
    server, port = start_server()
    os.environ["DEEPSEEK_API_KEY"] = "sk-selftest"
    os.environ["DEEPSEEK_BASE_URL"] = f"http://127.0.0.1:{port}"
    try:
        logs = []
        messages = [{"role": "user", "content": "开始"}]
        answer = agent.run_agent(messages, lambda text, tag=None: logs.append(text))
        ok = (
            answer == "自检通过"
            and len(MockDeepSeek.calls) == 2
            and any(m.get("role") == "tool" for m in messages)
        )
        check(ok, "Agent 工具循环与多轮消息")
    finally:
        server.shutdown()
        server.server_close()
        if os.path.exists(agent.MEMORY_FILE):
            os.remove(agent.MEMORY_FILE)
        if os.path.exists(agent.CONTEXT_FILE):
            os.remove(agent.CONTEXT_FILE)


def test_multi_agent():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockMultiDeepSeek)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    os.environ["DEEPSEEK_API_KEY"] = "sk-selftest"
    os.environ["DEEPSEEK_BASE_URL"] = f"http://127.0.0.1:{server.server_address[1]}"
    log_path = os.path.join(agent.WORKSPACE, "log.txt")
    with open(log_path, "w", encoding="utf-8") as fh:
        fh.write("ERROR: disk full\nERROR: timeout\n")
    try:
        logs = []
        answer = multi_agent.run_multi_agent(
            "分析 log.txt", lambda text, tag=None: logs.append(text)
        )
        roles = [c["messages"][0]["content"] for c in MockMultiDeepSeek.calls]
        ok = (
            answer == "最终结论：发现 3 个错误"
            and any("规划" in r for r in roles)
            and any("分析" in r for r in roles)
            and any("复核" in r for r in roles)
        )
        check(ok, "多 Agent 协作：规划 / 分析 / 复核")
    finally:
        server.shutdown()
        server.server_close()
        if os.path.exists(log_path):
            os.remove(log_path)
        if os.path.exists(agent.MEMORY_FILE):
            os.remove(agent.MEMORY_FILE)
        if os.path.exists(agent.CONTEXT_FILE):
            os.remove(agent.CONTEXT_FILE)


if __name__ == "__main__":
    print("开始自检")
    test_tools()
    test_agent_loop()
    test_multi_agent()
    print("自检完成")
