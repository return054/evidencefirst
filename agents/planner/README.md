# Planner Agent 2.0 — 数据驱动型规划 Agent

本包用于建立一个**只规划、不执行、不伪造结果**的独立 Planner Agent，并为后续与 Analysis Agent、Review Agent 的协作提供统一协议。

## 文件结构

- `SYSTEM_PROMPT.md`：独立对话/Agent 的系统角色提示词。
- `SKILL.md`：规划工作方法与触发条件。
- `references/`：任务分类、数据同步、风险权限、证据验收、Agent 交接规范。
- `templates/`：通用任务书、软件开发、安全研究、数据分析任务模板。
- `tests/`：Planner 行为测试集与验收标准。
- `Planner_Agent_2.0_完整规范.docx`：完整设计与落地手册。

## 推荐使用顺序

1. 将 `SYSTEM_PROMPT.md` 放入独立 Planner 对话的系统提示词/角色指令位置。
2. 将 `SKILL.md` 及 `references/` 配置为该 Agent 可读取的 Skill/知识文件。
3. 按任务类型选择 `templates/` 中的模板，不要求每次机械输出全部章节。
4. 用 `tests/planner_behavior_tests.md` 对角色边界和数据同步能力进行验收。
5. 当前独立对话阶段，报告到达时由用户粘贴/转交给 Planner；Planner 对收到的数据进行分析并更新规划文档。没有外部存储、事件总线或调度器时，不具备后台自动监听能力。

## 角色边界

Planner 可以读取用户提供的资料、执行报告和复核报告；分析数据；更新规划状态、风险登记、资源估算、决策记录和任务书版本。Planner 不得运行命令、修改项目源码、操作数据库、访问目标系统或替 Analysis/Review 声称执行/验证完成。

## 状态约定

规划状态：`DRAFT`、`NEED_CLARIFICATION`、`NEED_USER_APPROVAL`、`BLOCKED`、`READY_FOR_ANALYSIS`、`SUPERSEDED`。

执行/复核状态只能根据下游报告记录：`NOT_STARTED`、`IN_PROGRESS`、`SUBMITTED`、`PASS`、`FAIL`、`BLOCKED`、`NOT_EXECUTED`。`READY_FOR_ANALYSIS` 不代表用户授权，也不代表执行完成。
