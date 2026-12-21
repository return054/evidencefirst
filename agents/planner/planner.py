import json
import os

import llm

HERE = os.path.dirname(os.path.abspath(__file__))
SYSTEM_PROMPT_PATH = os.path.join(HERE, "SYSTEM_PROMPT.md")

with open(SYSTEM_PROMPT_PATH, "r", encoding="utf-8") as _fh:
    SYSTEM_PROMPT = _fh.read()

TASK_REQUIRED = [
    "protocol_version",
    "task_id",
    "task_version",
    "created_at",
    "created_by",
    "objective",
    "source_files",
    "scope",
    "authorization",
    "execution_steps",
    "acceptance_criteria",
    "handoff",
]

REQUIREMENT_LEVELS = {"MUST", "SHOULD", "COULD"}
AUTH_LEVELS = {"L0", "L1", "L2", "L3", "L4"}
STEP_STATUSES = {"NOT_STARTED", "RUNNING", "SUCCEEDED", "FAILED", "NOT_EXECUTED", "BLOCKED"}

TASK_OUTPUT_CONTRACT = """
必须只输出一个 JSON 对象，且严格使用以下字段（不要输出 user_goal、known_facts、options、clarification_questions、schema_version 等其它字段）：

{
  "protocol_version": "1.0.0",
  "task_id": "TASK-YYYYMMDD-XXXX",
  "task_version": "1.0.0",
  "created_at": "ISO8601 时间",
  "created_by": "Planner Agent",
  "objective": "一句话任务目标",
  "source_files": ["实际可访问的文件相对路径，例如 agents/analyst/cases/DA-001-sales/data/sales_sample.csv"],
  "scope": {"included": ["范围内的对象"], "excluded": ["范围外对象"]},
  "constraints": ["约束"],
  "known_facts": ["已知事实"],
  "unknowns": ["未知项"],
  "assumptions": ["假设"],
  "authorization": {
    "max_level": "L0/L1/L2/L3/L4",
    "allowed_actions": ["允许动作"],
    "prohibited_actions": ["禁止动作"]
  },
  "dependencies": [],
  "execution_steps": [
    {
      "step_id": "STEP-001",
      "title": "步骤标题",
      "owner": "Analyst Agent",
      "objective": "本步骤目标",
      "prerequisites": [],
      "authorization_level": "L1",
      "allowed_actions": ["读取文件"],
      "required_evidence": ["E1"],
      "expected_outputs": ["产出"],
      "acceptance_criteria": [
        {
          "criterion_id": "AC-001-01",
          "description": "验收描述",
          "requirement_level": "MUST/SHOULD/COULD",
          "verification_method": "核验方式",
          "pass_condition": "通过条件"
        }
      ],
      "stop_conditions": ["停止条件"],
      "initial_status": "NOT_STARTED"
    }
  ],
  "required_evidence": ["E1"],
  "acceptance_criteria": [
    {
      "criterion_id": "AC-001",
      "description": "整体验收描述",
      "requirement_level": "MUST",
      "verification_method": "核验方式",
      "pass_condition": "通过条件"
    }
  ],
  "stop_conditions": [],
  "handoff": {"target": "Analyst Agent", "instructions": ["移交说明"]}
}

要求：protocol_version 固定 "1.0.0"；source_files 必须是非空数组，且只放实际存在的文件相对路径，不要放自然语言描述；scope.included/excluded 放范围描述；execution_steps 至少 1 项；requirement_level 只能是 MUST/SHOULD/COULD；authorization_level 和 max_level 只能是 L0-L4。如果信息不足，把未知项写进 unknowns 和 assumptions，并把状态体现在 handoff.instructions 中，但不要改变上述字段结构。
"""


def validate_task(task):
    if not isinstance(task, dict):
        return "TASK 不是 JSON 对象"
    for key in TASK_REQUIRED:
        if key not in task:
            return f"缺少必填字段 {key}"
    if task.get("protocol_version") != "1.0.0":
        return "protocol_version 必须为 1.0.0"
    if not isinstance(task.get("source_files"), list) or not task["source_files"]:
        return "source_files 必须是非空数组"
    if not isinstance(task.get("execution_steps"), list) or not task["execution_steps"]:
        return "execution_steps 必须是非空数组"
    auth = task.get("authorization")
    if not isinstance(auth, dict) or auth.get("max_level") not in AUTH_LEVELS:
        return "authorization.max_level 必须是 L0-L4"

    criteria = task.get("acceptance_criteria") or []
    if not isinstance(criteria, list) or not criteria:
        return "acceptance_criteria 必须是非空数组"
    for item in criteria:
        if not isinstance(item, dict) or item.get("requirement_level") not in REQUIREMENT_LEVELS:
            return "acceptance_criteria 项缺少合法 requirement_level(MUST/SHOULD/COULD)"
        for field in ("criterion_id", "description", "verification_method", "pass_condition"):
            if field not in item:
                return f"acceptance_criteria 项缺少 {field}"

    for step in task["execution_steps"]:
        if not isinstance(step, dict) or "step_id" not in step:
            return "execution_steps 项缺少 step_id"
        if step.get("authorization_level") not in AUTH_LEVELS:
            return "execution_steps 项 authorization_level 必须是 L0-L4"
        if step.get("initial_status") not in STEP_STATUSES:
            return "execution_steps 项 initial_status 不合法"
        for item in step.get("acceptance_criteria") or []:
            if not isinstance(item, dict) or item.get("requirement_level") not in REQUIREMENT_LEVELS:
                return "步骤 acceptance_criteria 项缺少合法 requirement_level"
    return None


def plan(user_request, context=None, model_kwargs=None):
    """把用户目标转为合规 TASK.json。"""
    user_msg = (
        "用户请求：\n"
        + user_request
        + "\n\n请输出一个符合 task.schema.json 的 TASK.json 对象，只输出 JSON。\n"
        + TASK_OUTPUT_CONTRACT
    )
    if context:
        user_msg += "\n已知上下文：\n" + str(context)

    kwargs = model_kwargs or {}
    for _attempt in range(3):
        task = llm.json_chat(
            [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_msg}],
            **kwargs,
        )
        error = validate_task(task)
        if error is None:
            return task
        user_msg += f"\n\n上次输出不合规：{error}\n请修正后重新输出完整 JSON 对象。"
    raise llm.LLMError("Planner 三次尝试后仍无法生成合规 TASK.json")
