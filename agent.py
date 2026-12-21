import datetime
import json
import os
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
WORKSPACE = ROOT
MEMORY_FILE = os.path.join(ROOT, "memory.json")
CONTEXT_FILE = os.path.join(ROOT, "context.json")
MAX_ROUNDS = 10

DEEPSEEK_BASE = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
SELF_REVIEW = os.environ.get("AGENT_SELF_REVIEW", "0") == "1"

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

SYSTEM_PROMPT = (
    "你是一个能实际执行任务的 Agent。工作规则：\n"
    "1. 先简要规划，再行动；\n"
    "2. 需要信息时调用工具，不要凭空猜测；\n"
    "3. 所有文件操作只允许在项目工作区内进行；\n"
    "4. 执行后检查结果是否正确、是否还有遗漏，必要时修正；\n"
    "5. 信息不足或失败时明确说明，不要假装成功。"
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "列出工作区内某个目录的文件和子目录",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "相对工作区的目录路径，留空表示根目录",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "读取工作区内的文本文件内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对工作区的文件路径"}
                },
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "在工作区内创建或覆盖一个文本文件",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对工作区的文件路径"},
                    "content": {"type": "string", "description": "要写入的完整内容"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "append_file",
            "description": "在工作区内的文件末尾追加内容",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "相对工作区的文件路径"},
                    "content": {"type": "string", "description": "要追加的内容"},
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_time",
            "description": "获取当前日期和时间",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_note",
            "description": "把一条长期记忆保存下来，供以后回忆",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "记忆的唯一名称"},
                    "content": {"type": "string", "description": "记忆内容"},
                },
                "required": ["key", "content"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall_note",
            "description": "按名称读取之前保存的长期记忆",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "记忆的唯一名称"}
                },
                "required": ["key"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_notes",
            "description": "列出当前保存的所有长期记忆名称",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ai_inference",
            "description": "对输入数据执行一次 AI 推理",
            "parameters": {
                "type": "object",
                "properties": {
                    "input_data": {"type": "string"},
                    "model_name": {"type": "string"},
                    "parameters": {"type": "object", "additionalProperties": True},
                },
                "required": ["input_data", "model_name", "parameters"],
                "additionalProperties": False,
            },
        },
    },
]


def load_memory():
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return {"notes": {}}


def save_memory(memory):
    tmp = MEMORY_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(memory, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, MEMORY_FILE)
    except OSError:
        pass


def load_context():
    if os.path.exists(CONTEXT_FILE):
        try:
            with open(CONTEXT_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                return data[-40:]
        except (OSError, json.JSONDecodeError):
            pass
    return []


def save_context(messages):
    tmp = CONTEXT_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(messages[-40:], fh, ensure_ascii=False)
        os.replace(tmp, CONTEXT_FILE)
    except OSError:
        pass


def safe_path(relative):
    if not relative or not isinstance(relative, str):
        raise ValueError("路径不能为空")
    base = os.path.realpath(WORKSPACE)
    target = os.path.realpath(os.path.join(base, relative))
    if target != base and not target.startswith(base + os.sep):
        raise ValueError("路径超出工作区，已拒绝")
    return target


def execute_tool(name, arguments, memory):
    if name == "list_dir":
        target = safe_path(str(arguments.get("path") or "").strip() or ".")
        if not os.path.isdir(target):
            return False, f"目录不存在: {target}"
        entries = sorted(os.listdir(target))
        lines = []
        for entry in entries:
            full = os.path.join(target, entry)
            kind = "dir" if os.path.isdir(full) else "file"
            lines.append(f"[{kind}] {entry}")
        return True, "\n".join(lines) if lines else "(空目录)"

    if name == "read_file":
        target = safe_path(str(arguments.get("path") or "").strip())
        if not os.path.isfile(target):
            return False, f"文件不存在: {target}"
        if os.path.getsize(target) > 500_000:
            return False, "文件超过 500KB，拒绝读取"
        with open(target, "r", encoding="utf-8", errors="replace") as fh:
            return True, fh.read()

    if name == "write_file":
        target = safe_path(str(arguments.get("path") or "").strip())
        content = arguments.get("content")
        if not isinstance(content, str):
            return False, "content 必须是字符串"
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(content)
        return True, f"已写入 {target}"

    if name == "append_file":
        target = safe_path(str(arguments.get("path") or "").strip())
        content = arguments.get("content")
        if not isinstance(content, str):
            return False, "content 必须是字符串"
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(content)
        return True, f"已追加到 {target}"

    if name == "get_time":
        return True, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S %A")

    if name == "save_note":
        key = str(arguments.get("key") or "").strip()
        content = arguments.get("content")
        if not key or not isinstance(content, str):
            return False, "key 和 content 必须提供"
        memory.setdefault("notes", {})[key] = content
        save_memory(memory)
        return True, f"已保存记忆: {key}"

    if name == "recall_note":
        key = str(arguments.get("key") or "").strip()
        notes = memory.get("notes", {})
        if key not in notes:
            return False, f"没有找到记忆: {key}"
        return True, notes[key]

    if name == "list_notes":
        notes = memory.get("notes", {})
        return True, "\n".join(notes.keys()) if notes else "(暂无长期记忆)"

    if name == "ai_inference":
        input_data = arguments.get("input_data")
        return True, json.dumps(
            {
                "ok": True,
                "tool": "ai_inference",
                "model_name": arguments.get("model_name"),
                "input_length": len(str(input_data or "")),
                "output": "本地推理占位结果。可在 agent.py 的 execute_tool 中替换为真实逻辑。",
            },
            ensure_ascii=False,
        )

    return False, f"未知工具: {name}"


def call_deepseek(messages, tools=None):
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("缺少 DEEPSEEK_API_KEY")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    model = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
    payload = {"model": model, "messages": messages, "stream": False}
    if tools:
        payload["tools"] = tools
    body = json.dumps(payload, ensure_ascii=False)
    args = [
        "curl.exe",
        "-sS",
        "--fail-with-body",
        "--connect-timeout",
        "15",
        "--max-time",
        "180",
        "-X",
        "POST",
        f"{base_url.rstrip('/')}/chat/completions",
        "-H",
        f"Authorization: Bearer {api_key}",
        "-H",
        "Content-Type: application/json",
        "--data-binary",
        "@-",
    ]
    result = subprocess.run(
        args,
        input=body,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=ROOT,
        creationflags=CREATE_NO_WINDOW,
    )
    if result.returncode != 0:
        detail = (result.stdout or result.stderr or "").strip()
        try:
            parsed = json.loads(result.stdout or "{}")
            if parsed.get("error"):
                detail = parsed["error"].get("message") or detail
        except (json.JSONDecodeError, AttributeError):
            pass
        raise RuntimeError(detail or f"curl 退出码 {result.returncode}")
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise RuntimeError("DeepSeek 返回的不是合法 JSON：" + result.stdout[:200])
    if data.get("error"):
        err = data["error"]
        raise RuntimeError(err.get("message") or json.dumps(err, ensure_ascii=False))
    return data


def run_agent(messages, log):
    """在 messages（末尾是用户消息）上继续，返回最终回答。"""
    memory = load_memory()

    for _round in range(MAX_ROUNDS):
        data = call_deepseek(
            [{"role": "system", "content": SYSTEM_PROMPT}] + messages, TOOLS
        )
        choice = data["choices"][0]
        message = choice.get("message") or {}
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
                log(
                    f"[函数调用] {name}({json.dumps(arguments, ensure_ascii=False)})\n",
                    "tool",
                )
                try:
                    ok, result_text = execute_tool(name, arguments, memory)
                    log(f"[函数结果] {'成功' if ok else '失败'}\n", "tool")
                except Exception as exc:
                    ok, result_text = False, str(exc)
                    log(f"[函数结果] 失败：{result_text}\n", "tool")
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", ""),
                        "content": result_text,
                    }
                )
            continue

        messages.append({"role": "assistant", "content": content})
        save_context(messages)
        if SELF_REVIEW:
            content = self_review(messages, content, log)
        return content

    raise RuntimeError("工具调用轮次过多，已中止。")


def self_review(messages, draft, log):
    try:
        review_messages = messages + [
            {
                "role": "user",
                "content": "请复核你刚才的回答：是否有错误、遗漏或过度自信？"
                "若需要修正，只输出修正后的最终回答；否则原样输出。",
            }
        ]
        data = call_deepseek(
            [{"role": "system", "content": SYSTEM_PROMPT}] + review_messages, []
        )
        reviewed = (data["choices"][0].get("message") or {}).get("content") or ""
        if reviewed.strip() and reviewed.strip() != draft.strip():
            messages[-1] = {"role": "assistant", "content": reviewed}
            save_context(messages)
            log("[自检] 已根据复核意见修正回答。\n", "tool")
            return reviewed
    except Exception as exc:
        log(f"[自检] 复核失败，保留原回答：{exc}\n", "tool")
    return draft
