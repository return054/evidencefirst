# Future AGI Agent 规则体系修订报告

**报告编号：** FGA-RULES-REVISION-20261222-001  
**报告日期：** 2026-12-22  
**报告性质：** 规则体系修订记录与一致性终检（待项目维护者审阅）  
**执行者：** TraeCode Agent  
**涉及目录：** D:\1\future-agi-agent\rules\

---

## 一、修订背景

Future AGI Agent 规则体系采用三层结构：通用基座（SHARED_RULES.md）+ 共享协议（SHARED_PROTOCOL.md）+ 角色规则（基础 RULES + 附加 ADDITIONAL_RULES）。

本轮修订前的一致性检查发现 4 项问题（N1~N4），经用户裁决后全部处理。本报告为修订记录与验证结果，同时作为 SHARED_RULES §13 / SHARED_PROTOCOL 第十七章所要求的修改记录依据，供维护者批准时使用。

事件背景说明：会话初期粘贴的 REVIEWER_RULES.md（R-RULE 系列）并非错误文件，而是发送顺序错误——它是 Reviewer 基础规则，当时被误当作通用基座发送。真正的通用基座 SHARED_RULES.md 已于会话中补齐。该事件曾导致 R-RULE 文件中 REVIEW.json 字段清单一度成为唯一定义来源，本轮已由 SHARED_PROTOCOL 第八章正式接管。

## 二、修订内容明细

### N1｜SHARED_RULES §十 状态定义与协议冲突（严重，已修复）

**问题：** 原 §十将 PASS/FAIL 用作步骤状态，并把 PLANNED、REJECT 混入同一状态表，与 SHARED_PROTOCOL §5.2（步骤状态为 SUCCEEDED/FAILED，PASS/FAIL/REJECT 保留给复核裁决维度）直接冲突，且两份治理文件间无优先级裁决机制。

**修订：** §十整体替换为"状态真实性与状态维度规则"，按用户提供的文本执行：
- 10.1 任务状态（CREATED~CANCELLED 十态）
- 10.2 执行步骤状态（NOT_STARTED/RUNNING/SUCCEEDED/FAILED/NOT_EXECUTED/BLOCKED），明文禁止用 PASS、FAIL 或 REJECT 替代步骤状态
- 10.3 复核裁决（PASS/REJECT/BLOCKED/FAIL，仅 Reviewer 可提交）
- 10.4 状态真实性（六条禁令）
- 明文规定"以 SHARED_PROTOCOL.md 为唯一数据协议依据；出现差异先暂停交接，不得由 Agent 自行选择解释"

**位置：** rules/SHARED_RULES.md L131-L200  
**验证：** 读回核对通过，与 SHARED_PROTOCOL §5 完全对齐。

### N2｜REVIEW.json finding 缺 impact 字段（中，已修复）

**问题：** REVIEWER_ADDITIONAL_RULES RA-009 要求每个 finding 明确"实际影响"，但 SHARED_PROTOCOL §8.3 的 finding 对象无对应字段。

**修订：** §8.3 finding 字段列表在 description 之后加入 impact（必填），并注明"impact 为必填字段，必须说明该缺陷对任务结果的实际影响"；示例 JSON 同步加入 `"impact": "导致核心结论无法确认，阻止当前任务放行"`。

**位置：** rules/SHARED_PROTOCOL.md L693-L706（字段定义）、L732-L736（示例）  
**验证：** 读回核对通过。RA-009 的"实际影响"要求现有明确数据落点。

### N3｜PA-004 分类维度混淆 + 验收条件无结构（中，已修复）

**问题：** 原 PA-004 将 MUST/SHOULD/COULD（要求优先级）与 OUT_OF_SCOPE（范围归属）混为同一枚举；TASK.json 的 acceptance_criteria 为无结构的字符串数组，无法承载该分类。

**修订：**
1. SHARED_PROTOCOL §8.1：acceptance_criteria 数组元素（任务级与步骤级）结构化为 criterion_id / description / requirement_level / verification_method / pass_condition 五字段；requirement_level 只允许 MUST/SHOULD/COULD；范围外事项（OUT_OF_SCOPE）归 scope.excluded。任务级与步骤级示例 JSON 均已更新。
2. PLANNER_ADDITIONAL_RULES PA-004：标题改为"区分要求等级与范围归属"，明确两个维度独立表达。

**位置：** rules/SHARED_PROTOCOL.md L447-L461（结构定义）、L515-L523（步骤级示例）、L530-L540（任务级示例）；rules/PLANNER_ADDITIONAL_RULES.md L50-L63  
**验证：** 读回核对通过。

### N4｜三份基础角色规则文件缺位（部分完成）

**用户裁决：** 保留 P/A/R 三组基础规则文件，不合并、不删除编号。

**处理结果：**
1. REVIEWER_RULES.md（FGA-REVIEWER-RULES-001，R-RULE-001~012）：已落盘至 rules/REVIEWER_RULES.md，内容为用户会话初期提供的原文，未做改动。
2. PLANNER_RULES.md（P-RULE）、ANALYST_RULES.md（A-RULE）：经全盘搜索（d:\1 全部文件、项目记忆库），确认无既有内容。phase0 审计报告仅将 ANALYST_RULES.md 列为 PHASE 1 待产出物（含 L0~L4 逐动作自查表要求，见 phase0-audit/ANALYST_PERMISSION_AUDIT.md L8、L32）。用户告知该项目的完整版本存在于其他位置，将另行获取，本次不做起草。

## 三、规则体系登记总表（修订后）

| # | 文件 | 编号 | 层级 | 规则系列 | 状态 |
|---|---|---|---|---|---|
| 1 | SHARED_RULES.md | FGA-SHARED-RULES-001 | 通用基座 | SH（编号待回填） | PROPOSED，本轮修订 |
| 2 | SHARED_PROTOCOL.md | FGA-SHARED-PROTOCOL-001 v1.0.0 | 共享协议 | SP | PROPOSED，本轮修订 |
| 3 | PLANNER_RULES.md | FGA-PLANNER-RULES-001 | Planner 基础 | P-RULE | **待从项目完整版获取** |
| 4 | PLANNER_ADDITIONAL_RULES.md | FGA-PLANNER-ADD-001 | Planner 附加 | PA-001~018 | PROPOSED，本轮修订（PA-004） |
| 5 | ANALYST_RULES.md | FGA-ANALYST-RULES-001 | Analyst 基础 | A-RULE | **待从项目完整版获取** |
| 6 | ANALYST_ADDITIONAL_RULES.md | FGA-ANALYST-ADD-001 | Analyst 附加 | AA-001~030 | PROPOSED，未改动 |
| 7 | REVIEWER_RULES.md | FGA-REVIEWER-RULES-001 | Reviewer 基础 | R-RULE-001~012 | PROPOSED，本轮落盘 |
| 8 | REVIEWER_ADDITIONAL_RULES.md | FGA-REVIEWER-ADD-001 | Reviewer 附加 | RA-001~034 | PROPOSED，未改动 |

注：因所有文件均为 PROPOSED（未生效草案），本轮修订未提升版本号；批准生效时建议以本报告作为修改记录依据（含修改原因、影响范围、验证结果）。

## 四、一致性终态

本轮修订后，已知矛盾清零：

- 步骤/任务/裁决三维度状态定义：SHARED_RULES §十 与 SHARED_PROTOCOL §5 完全一致，协议为唯一数据依据
- finding 数据结构：RA-009 ↔ SHARED_PROTOCOL §8.3（含 impact）对齐
- 验收条件结构：PA-004 ↔ SHARED_PROTOCOL §8.1 对齐
- REVIEW.json 字段：REVIEWER_RULES §十输出清单为 SHARED_PROTOCOL §8.3 的子集（协议另有 protocol_version/reviewer/reviewed_at），兼容
- 版本链、授权链、返工链、证据编号链：此前已验证闭环，本轮修订未触及

已知低优先级遗留（不阻断后续工作）：
1. SHARED_RULES.md 各节条目尚未嵌入 SH-xx-xxx 规则编号（编号体系已在 SHARED_PROTOCOL §12 定义）
2. RA-010 的"建议定义"措辞已被协议第九章取代，措辞冗余但无冲突
3. SHARED_PROTOCOL 示例中时区为 +09:00（示例性质，非约束内容）

## 五、后续路线（用户已定顺序）

| 顺序 | 工作 | 状态 |
|---|---|---|
| 1 | 修复 SHARED_RULES §十 | ✅ 本轮完成 |
| 2 | 补齐三份基础角色规则 | 🟡 REVIEWER_RULES 完成；P/A 待从项目完整版获取 |
| 3 | REVIEW.json 增加 impact | ✅ 本轮完成 |
| 4 | TASK.json 分类字段调整 | ✅ 本轮完成 |
| 5 | 生成五份 JSON Schema | ⏳ 待基础规则补齐后实施 |
| 6 | 建立正例、反例和 12 个工作流测试 | ⏳ Schema 完成后 |
| 7 | 维护者最终批准 | ⏳ 最后执行 |

## 六、结论

规则文本层的四项已决问题（N1~N3 及 N4 的 Reviewer 部分）全部修复并逐处读回验证。体系现有 8 份文件中 6 份就位，PLANNER_RULES.md 与 ANALYST_RULES.md 等待从项目完整版获取。下一执行单元为 Schema 实现，其前置条件是基础规则文件补齐，以避免 Schema 完成后因 P/A 基础规则的字段需求而返工。

**本报告所有修订均可通过上述文件路径与行号核验，未包含未经实际读回验证的结论。**
