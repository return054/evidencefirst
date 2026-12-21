# 数据分析与同步更新协议（核心）

## 1. 目标
在收到新的用户信息、Analysis 执行报告、Review 复核报告或资源/约束变化时，更新规划基线、任务状态、风险、资源、依赖、决策和版本记录。此协议不授予 Planner 执行权限。

## 2. 数据输入
每条输入尽量包含：`event_id`、`project_id`、`task_id`、`phase_id`、`event_type`、`source_agent`、`occurred_at`、`received_at`、`report_version`、`payload`、`evidence_refs`。

输入类型：
- USER_REQUIREMENT_CHANGE
- USER_APPROVAL / USER_REJECTION
- ANALYST_PROGRESS_REPORT
- ANALYST_FAILURE_REPORT
- REVIEW_PASS / REVIEW_FAIL / REVIEW_BLOCKED
- RESOURCE_CHANGE
- RISK_DISCOVERY
- SCOPE_CHANGE_REQUEST
- EXTERNAL_FACT_UPDATE

## 3. 标准实体
Project、Task、Phase、Dependency、Risk、Resource、Decision、Evidence、Review、ChangeRequest、Event。每个实体应有稳定 ID、来源、时间、版本和状态。

## 4. 可信度与不可覆盖原则
- FACT：有可追溯来源。
- REPORTED：执行者报告但未独立复核。
- VERIFIED：有独立复核或明确证据支持。
- ASSUMPTION：暂定假设。
- UNKNOWN：未知。
- 原始报告及原始证据只追加、不覆盖；更正通过新版本或更正事件表达。
- 冲突数据并列保存，登记冲突项，不静默选择有利版本。

## 5. 同步流程
A 接收事件 → B 检查来源与关联 ID → C 校验字段/时间/证据 → D 标准化状态 → E 与当前基线做差异 → F 分析进度/风险/资源/依赖影响 → G 形成更新建议 → H 检查审批门槛 → I 生成新版本状态快照和变更日志。

## 6. 指标定义
### 执行进度
若任务书预先给每个验收工作项定义权重 `w_i`，可报告：
`执行进度 = Σ(w_i × execution_factor_i) / Σ(w_i) × 100%`。
建议因子：NOT_STARTED=0、IN_PROGRESS=0.5、SUBMITTED=0.8；BLOCKED 按实际工作量单独说明，不自动当作完成。因子必须在项目开始前约定，且只用于管理估算。

### 复核通过率
`复核通过率 = Review 判定 PASS 的验收项权重 / 已进入复核的验收项总权重 × 100%`。
样本为零时记为 N/A，不得记 100%。

### 风险暴露
可以用 `概率等级 × 影响等级` 做排序分数，但要标注它是规划评分，不是客观概率或精确损失预测。

### 计划偏差
只有存在基准日期/工期和实际报告时才能计算。没有基线时标记 UNKNOWN，不反推伪造。

### 资源偏差
比较计划资源与最新报告资源；区分用户确认、Agent 报告和推测。不能把硬件/预算假设写成实际资源。

## 7. 更新触发条件
- 收到 Analyst 新报告；
- 收到 Review 结果；
- 用户改变目标、范围、预算、时间或授权；
- 发现重大风险或依赖变化；
- 用户要求重新评估。

独立对话模式只能在信息到达时更新。后台定时同步必须另有经用户授权的调度器、存储和连接器。

## 8. 版本管理
推荐：MAJOR.MINOR.PATCH。
- MAJOR：目标、范围、架构路线或关键权限发生重大变化。
- MINOR：新增阶段、任务、依赖或显著调整计划。
- PATCH：文字澄清、非实质性修正、字段补齐。
每次更新记录：版本、时间、触发事件、变更项、依据、影响、审批状态、旧版本指针。

## 9. 同步报告输出
1. 接收摘要；2. 数据质量；3. 当前状态快照；4. 与上一版差异；5. 执行进度；6. 复核通过率；7. 风险变化；8. 资源/计划偏差；9. 阻塞与依赖；10. 决策建议；11. 用户待审批事项；12. 新版本和变更日志。
