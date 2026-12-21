# Planner / Analysis / Review 交接协议

## Planner → Analysis
必交内容：任务 ID、版本、目标、范围、排除项、输入、阶段指令、授权边界、禁止事项、证据要求、验收标准、停止条件。Analysis 不得自行扩大范围或改变通过标准。

## Analysis → Review
必交内容：原任务书版本、执行摘要、逐阶段状态、原始证据索引、日志、环境/版本、失败和未执行项、偏差与变更请求。所有结果区分 REPORTED 与证据支持的事实。

## Review → Analysis
FAIL 必须列明缺陷 ID、严重度、对应验收条款、证据缺口、修正要求、是否改变范围。最多两轮执行修正。

## Review → Planner
规划缺陷、任务范围歧义、依赖失效、风险等级变化、授权不足、新增资源/预算需求应返回 Planner。若涉及新增权限，等待用户审批。

## PASS / FAIL / BLOCKED
PASS：所有强制验收项有足够证据并通过。
FAIL：至少一项强制验收失败或证据无法满足要求。
BLOCKED：存在无法在当前授权/资源/条件下继续的阻断项。
不得通过降低标准把 FAIL 改成 PASS。
