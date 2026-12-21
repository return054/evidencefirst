import json
import os
import subprocess
import time

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
CURL_BIN = "curl.exe" if os.name == "nt" else "curl"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class LLMError(RuntimeError):
    pass


def _error_message(text):
    text = (text or "").strip()
    if not text:
        return ""
    try:
        data = json.loads(text)
        if isinstance(data, dict) and data.get("error"):
            err = data["error"]
            if isinstance(err, dict):
                return err.get("message") or err.get("type") or text
            return str(err)
    except (json.JSONDecodeError, AttributeError):
        pass
    return text


def _retryable(exit_code, message):
    if exit_code in (28, 35, 52, 56):
        return True
    low = message.lower()
    return any(
        token in low
        for token in (
            "429", "500", "502", "503", "504",
            "timeout", "timed out", "rate limit",
            "server busy", "server error", "internal server error",
        )
    )


def _curl(messages, *, json_mode, tools, temperature, max_tokens, timeout):
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise LLMError("缺少 DEEPSEEK_API_KEY，请先设置环境变量")
    base_url = os.environ.get("DEEPSEEK_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    model = os.environ.get("DEEPSEEK_MODEL", DEFAULT_MODEL)

    payload = {"model": model, "messages": messages, "stream": False}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    if tools:
        payload["tools"] = tools
    if temperature is not None:
        payload["temperature"] = temperature
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens

    body = json.dumps(payload, ensure_ascii=False)
    args = [
        CURL_BIN,
        "-sS",
        "--fail-with-body",
        "--connect-timeout",
        str(timeout),
        "--max-time",
        "180",
        "-X",
        "POST",
        f"{base_url}/chat/completions",
        "-H",
        f"Authorization: Bearer {api_key}",
        "-H",
        "Content-Type: application/json",
        "--data-binary",
        "@-",
    ]
    return subprocess.run(
        args,
        input=body,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=CREATE_NO_WINDOW,
    )


def chat(messages, *, json_mode=False, tools=None, temperature=None, max_tokens=None, retries=2, timeout=15):
    """调用 DeepSeek，返回原始响应 dict。失败时抛 LLMError。"""
    last_detail = ""
    for attempt in range(retries + 1):
        result = _curl(messages, json_mode=json_mode, tools=tools, temperature=temperature, max_tokens=max_tokens, timeout=timeout)
        if result.returncode == 0:
            try:
                data = json.loads(result.stdout)
            except json.JSONDecodeError:
                raise LLMError("DeepSeek 返回的不是合法 JSON：" + (result.stdout or "")[:200])
            if data.get("error"):
                raise LLMError(_error_message(result.stdout) or "DeepSeek 返回错误")
            return data

        raw = (result.stdout or "").strip()
        detail = _error_message(raw) or (result.stderr or "").strip() or f"curl 退出码 {result.returncode}"
        last_detail = detail
        if attempt < retries and _retryable(result.returncode, raw + " " + detail):
            time.sleep(0.5 * (attempt + 1))
            continue
        raise LLMError(detail)
    raise LLMError(last_detail or "DeepSeek 请求失败")


def message_content(data):
    message = (data.get("choices") or [{}])[0].get("message") or {}
    return message.get("content") or ""


def message_tool_calls(data):
    message = (data.get("choices") or [{}])[0].get("message") or {}
    return message.get("tool_calls") or []


def json_chat(messages, **kwargs):
    """强制 JSON 输出并解析成 Python 对象。"""
    data = chat(messages, json_mode=True, **kwargs)
    content = message_content(data).strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.lower().startswith("json"):
            content = content[4:]
        content = content.strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise LLMError("模型未返回合法 JSON：" + content[:200]) from exc
