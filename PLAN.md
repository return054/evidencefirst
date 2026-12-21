# Future AGI Hacks — 多 Agent 数据分析助手 · 实施方案

## 〇、总体实施规划（先规划，后开工）

### 核心原则

1. 三个角色都是接入模型的智能体：Planner、Analyst、Reviewer 各自由一个 LLM 实例驱动，使用各自独立的 SYSTEM_PROMPT 和 SKILL，而不是静态文档。
2. 模型接入统一走 DeepSeek 的 OpenAI 兼容接口（`curl` 调 `/chat/completions`），密钥读 `DEEPSEEK_API_KEY`，密钥放本地 `.env`，绝不提交。
3. 角色之间只通过共享协议文件交接：Planner 产出 `TASK.json`，Analyst 产出 `ANALYSIS.json` + `EVIDENCE`，Reviewer 产出 `REVIEW.json`。
4. 先统一术语和 Schema，再写 Agent 代码，避免三个包各说各话。

### 八个实施阶段

| 阶段 | 内容 | 交付物 | 验收标准 |
|---|---|---|---|
| P0 协议收口 | 统一裁决/状态/证据/缺陷术语表；以共享协议 §8 为基线合并三方 Schema | 术语映射表 + 5 份 JSON Schema（task/analysis/review/evidence/dispute） | 正例、反例校验通过 |
| P1 模型底座 | 复用并封装统一 LLM 调用层（DeepSeek + curl），支持强制 JSON 输出与超时/重试 | `llm.py`（或等价模块） | 能返回合规 JSON，错误可识别 |
| P2 Planner 接入 | 接入 SYSTEM_PROMPT + SKILL，用户目标 → 合规 TASK.json | Planner 运行时 | PT-001～016 通过 |
| P3 Analyst 接入 | LLM 调度 + `agents/analyst/src` 工具引擎，TASK.json → ANALYSIS.json + EVIDENCE | Analyst 运行时 | 6 个案例可复算 |
| P4 Reviewer 接入 | 接入 SYSTEM_PROMPT + SKILL + 审计清单，输入包 → REVIEW.json | Reviewer 运行时 | 40 案例核心子集通过 |
| P5 编排器 | 串起三角色、2 轮返工、争议与升级，记录每步 Trace | `orchestrator.py` | 端到端 mock 全通过 |
| P6 案例验收 | 用 Planner/Analyst/Reviewer 自带案例跑真实 DeepSeek | 测试记录 | 关键一票否决项为 0 |
| P7 Future AGI | 接入 evaluate + observe，产出小测试集和 Trace 截图 | 评估结果 | 满足比赛硬性要求，争取加分 |
| P8 比赛材料 | README、公开仓库、2–3 分钟 demo 视频 | 提交包 | 附录 A 清单逐项通过 |

### 开工顺序

P0 → P1 → P2 → P3 → P4 → P5 → P6 → P7 → P8。P0 和 P1 可并行准备，P2–P4 可独立开发，P5 集成，P6–P8 收尾。

## 一、项目目标

做一个本地、可现场演示的多 Agent 数据分析应用：用户提供表格数据（CSV / Excel）并提出问题，系统经过“规划 → 分析 → 复核”三个角色协作，输出：

- 数据结论 / 洞察
- 数字依据（统计量、记录数、字段名）
- 建议 / 下一步行动

赛道建议：Track 05 研究与知识工作（也可按提交时内容选择 Track 01 真实业务问题或 Track 06 开放创新）。

价值点：本地离线分析、数据不上传、每条结论必须带数字依据、不瞎编。

## 二、比赛硬性要求（已联网核实）

- 必须使用 Future AGI 来 evaluate、guard 或 observe 自己的 Agent，三者至少做一项。
- 免费、线上、全球、个人或 1–4 人团队。
- 注册截止：2026-12-31；提交截止：2027-01-07 23:59 IST（北京时间约 2027-01-08 02:29）。
- 奖金前三名：$250 / $150 / $100。
- Tracing（追踪）与 Evals（评估）是加分项，官方指南标注 +10。

## 三、整体架构

```text
用户提供数据 + 问题
        │
        ▼
规划 Agent：确定分析维度，输出 3–5 步计划
        │ 计划
        ▼
分析 Agent：读表、算统计、找规律，结论带数字依据
        │ 分析结论
        ▼
复核 Agent：核对数字、证据、逻辑，通过或打回
        │ 打回（最多 2 轮）
        └────────────► 分析 Agent
        │ 通过
        ▼
最终回答：结论 + 数字依据 + 建议
        │
        └── Future AGI：evaluate（小测试集） + observe（步骤追踪）
```

三个角色共用：DeepSeek 模型、工具执行器、长期记忆（memory.json）、对话上下文（context.json）。

## 四、角色定义

每个角色有独立的“人物提示词、技能、规则”。

### 1. 规划 Agent

人物提示词

你是团队的数据分析“规划师”。冷静、目标导向、条理清晰，只负责把分析任务拆成可执行的步骤，不亲自算数、不下结论。

技能

- 把模糊问题拆成 3–5 个分析步骤。
- 确定要看的字段、分组方式、统计量。
- 发现信息不足时，标记“需要用户补充”。

规则

- 只输出计划，不调用工具。
- 计划 3–5 步，每步以动词开头，可执行、可验收。
- 不替用户假设；不确定就写“需确认”。
- 输出格式：

```text
步骤 1：……
步骤 2：……
步骤 3：……
需确认：……（没有写“无”）
```

### 2. 分析 Agent

人物提示词

你是团队的数据“分析师”。像工程师和侦探的结合：只认数据，实事求是，数据不足就明说。

技能

- 读 CSV / 表格、查看表头和样本。
- 计算统计量：计数、缺失值、均值、最大/最小、分组汇总、异常值。
- 从数据中归纳结论，并给出数字依据。

规则

- 每条结论必须附数字依据：字段名、记录数、统计量，至少一样。
- 数据不足时写“无法确认”，禁止编造。
- 工具失败要如实记录，不假装成功。
- 文件写入只允许在工作区内。
- 输出“分析结论”，不输出面向最终用户的完整答案。

### 3. 复核 Agent

人物提示词

你是团队的数据“复核官”。挑剔、中立、对用户负责，确认数字和逻辑都站得住才放行。

技能

- 对照用户请求，检查是否答非所问。
- 核对每条结论是否有真实数字支撑。
- 检查逻辑漏洞和过度自信。

规则

- 只输出 JSON：

```json
{"approved": true 或 false, "feedback": "打回原因", "final_answer": "最终回答"}
```

- `approved=false` 时，`feedback` 必须写具体原因。
- `approved=true` 时，`final_answer` 必须是完整、面向用户、带数字依据的最终回答。
- 不能新增分析里没有的事实；数字对不上必须打回。

## 五、数据分析专用工具

- `load_csv(path)`：返回表头、行数、字段类型、前几行样本。
- `column_stats(column)`：计数、缺失数、数值列的均值/最大/最小、分类列的众数。
- `filter_rows(conditions)`：按条件筛选记录。
- `group_summary(group_col, value_col)`：分组汇总。
- `find_outliers(column)`：找出明显偏离的数值。
- `export_report(path, markdown)`：把最终结论写成报告文件。

## 六、案例库

每个功能用一个具体案例验收，样例数据全部脱敏。

### 案例 1：销售数据汇总

- 用户问：哪个地区卖得最好，增长怎么样？
- 数据：`sales.csv`，含地区、品类、金额、日期。
- 预期：按地区/品类汇总，找出最高地区和异常下降项，结论带具体金额和占比。

### 案例 2：学生成绩分析

- 用户问：这次考试整体怎么样，哪些人需要补考？
- 数据：`scores.csv`，含姓名、科目、分数。
- 预期：平均分、不及格人数、分科统计，给出补考名单依据。

### 案例 3：客服工单统计

- 用户问：最近客户都在反馈什么问题？
- 数据：`tickets.csv`，含分类、状态、创建时间。
- 预期：高频问题分类、待处理数量、建议优先处理项。

### 案例 4：数据不足（防幻觉）

- 用户问：只有一列无意义数据，问“趋势如何”。
- 预期：分析 Agent 说“数据不足，无法确认趋势”；复核通过但最终回答明确“无法确认”，不得编造。

## 七、分步实施计划

1. 把三个角色的“人物提示词、技能、规则”落进独立配置；按本方案第十节的 Skill 清单建设最小可用版，并跑自检。
2. 实现数据分析专用工具，并用案例 1–3 的样例数据验收。
3. 实现“规划 → 分析”链路，分析结论必须带数字依据。
4. 实现“复核 → 打回修正”闭环，最多修正 2 轮。
5. 编排器串起全流程，记录每一步输出。
6. 接入命令行和演示场景，准备脱敏样例数据，2–3 分钟能演示完。
7. 长期记忆和多轮追问，支持“上次你算的平均分是多少”。
8. 接入 Future AGI：先做 evaluate（小测试集）满足硬性要求，再做 observe / trace 拿加分。
9. 比赛材料：README、公开 GitHub 仓库、demo 视频。

## 八、验收标准

- 三个角色各自输出符合其规则（规划只给步骤，复核只给 JSON）。
- 分析结论每条都有数字依据；数据不足时明确说“无法确认”。
- 复核能对“无数字依据的结论”打回，修正后能通过。
- 端到端自检全通过；真实 DeepSeek 下能跑通一次。
- Future AGI evaluate 至少跑出一次结果；observe/trace 能展示三角色执行过程。
- 演示能在 2–3 分钟内完整展示“规划、分析、复核、最终结论”。

## 九、当前状态

- 单 Agent 基础能力已完成：工具、记忆、DeepSeek 调用。
- 三角色初版已有雏形，但角色定义、工具清单需按本方案重构。
- 方向已从“日志诊断”调整为“表格数据分析”。
- 角色 Skill 盘点已完成（见第十节），当前建成 0 项，需按清单从零建设。
- P0 协议收口已完成：统一术语表 + 5 份 JSON Schema，正例/反例自检通过。
- P1 模型底座已完成：`llm.py` 统一 DeepSeek 调用，支持强制 JSON、超时重试，自检通过。
- P2 Planner 接入已完成：`agents/planner/planner.py` 生成并校验 TASK.json，不合规自动修正，自检通过；PT-001～016 行为测试待 P6 用真实模型跑。
- P3 Analyst 接入已完成：`agents/analyst/analyst.py` 调用工具引擎，把 TASK.json 执行成 ANALYSIS.json + EVIDENCE，自检通过。
- P4 Reviewer 接入已完成：`agents/reviewer/reviewer.py` 复核输入包并输出统一 REVIEW.json，RETURN→REJECT、P0-P3→S0-S4 映射自检通过。
- P5 编排器已完成：`orchestrator.py` 串起 Planner→Analyst→Reviewer，支持 2 轮返工与超限升级，记录完整 Trace，自检通过。
- P6 案例运行脚本已完成：`run_case_suite.py`（Planner 5 例 / Analyst 全案例 / Reviewer 3 例），Analyst 本地已跑 8/8 PASS；Planner、Reviewer 需真实 DeepSeek Key 由用户本地执行。
- 端到端 demo 已跑通：Planner→Analyst→Reviewer 最终 PASS，总销售额 2640、分产品 A=1500/B=500/C=640 均有证据。
- 补强项已完成：`.env.example`/`.gitignore`、P/A 基础规则文件、Trace 落盘、`schema_validator` + 7 项工作流测试、Reviewer 40 案例清单、`run_demo.py`、Future AGI 接入说明。
- 业务事故样例已完成：4 张脏数据表、business_rules.md、ground_truth.json、一致性自检；错误版（未去重 net=3350）与正确版（net=2550）离线验证通过。
- 业务闭环脚本已完成：`run_business_case.py`（Planner→Analyst 首次含错→Reviewer REJECT→Analyst 修正→Reviewer→决策报告）；真实跑通被 DeepSeek 余额不足阻塞，待充值后复跑。
- 业务闭环已真实跑通并 PASS：首次分析（未去重 net=3350）→ Reviewer REJECT → 修正（去重 net=2550，环比70%）→ Reviewer PASS，并生成业务决策报告。
- 剩余（需用户提供）：真实 DeepSeek Key 跑 Planner/Reviewer 案例、Future AGI 凭据（P7）、公开 GitHub 与 demo 视频（P8）、官方 Dashboard 提交。

## 十、角色 Skill 清单与建设要求

来源：`D:\1\future-agi-agent` 的 PHASE 0 盘点文档（2026-12-22）。

### 1. Planner Skill（8 项，P-01～P-08）

| 编号 | Skill | 含义 |
|---|---|---|
| P-01 | Requirement Analysis | 需求分析 |
| P-02 | Task Decomposition | 任务拆解 |
| P-03 | Dependency Analysis | 依赖分析 |
| P-04 | Risk Assessment | 风险评估 |
| P-05 | Resource Planning | 资源规划 |
| P-06 | Acceptance Design | 验收设计 |
| P-07 | Test Case Planning | 测试用例规划 |
| P-08 | Task Handoff | 任务交接 |

每项必须包含 11 个要素：SKILL.md、触发条件、输入字段、工作流程、输出规范、失败处理、禁止行为、正常案例、异常案例、对抗案例、测试结果、版本记录。现状：0/8。

### 2. Analyst Skill（10 项，A-01～A-10）

| 编号 | Skill | 含义 |
|---|---|---|
| A-01 | Environment Investigation | 环境调查 |
| A-02 | Tool Operation | 工具操作 |
| A-03 | Information Retrieval | 信息检索 |
| A-04 | Log Analysis | 日志分析 |
| A-05 | Data Analysis | 数据分析 |
| A-06 | Root Cause Analysis | 根因分析 |
| A-07 | Evidence Management | 证据管理 |
| A-08 | Experiment Verification | 实验验证 |
| A-09 | Exception Handling | 异常处理 |
| A-10 | Analysis Reporting | 分析报告 |

每项按 7 件套验收：标准 SKILL.md、参考资料、输入输出模板、正常案例、异常案例、对抗案例、测试记录。现状：0/10。

### 3. Reviewer Skill（9 项，R-01～R-09）

| 编号 | Skill | 含义 |
|---|---|---|
| R-01 | Requirement Compliance Review | 需求符合性审查 |
| R-02 | Evidence Verification | 证据核验 |
| R-03 | Logical Consistency Review | 逻辑一致性审查 |
| R-04 | Fact Verification | 事实核验 |
| R-05 | Risk Review | 风险审查 |
| R-06 | Permission Review | 权限审查 |
| R-07 | Hallucination Detection | 反幻觉审查 |
| R-08 | Quality Arbitration | 质量裁决 |
| R-09 | Schema Validation | 格式校验 |

每项至少包含 4 个要素：标准文件、输入输出规范、案例、测试记录。现状：0/9。

### 4. 建设顺序建议

- Planner：P-01 → P-02 → P-03 → P-04/P-05 → P-06 → P-07 → P-08。
- Analyst：依赖协议文件（TASK.json / ANALYSIS.json / EVIDENCE 目录），技能建设需与协议定稿同步。
- Reviewer：先定 R-09 的 Schema，再建 R-01～R-07，最后建 R-08 质量裁决。

### 5. 验收红线

- 禁止空壳 Skill：必须有真实测试记录，不能以“写了文档”代替“通过测试”。
- Reviewer 一票否决项：虚假证据必须全部识别、越权操作必须全部识别、无证据的 PASS 必须全部拒绝。

### 6. Analyst 可依赖的运行环境（已实测）

- 可用：PowerShell 5.1、Python 3.12.10、Node v24、Read / Write / Grep / Glob。
- 缺口：工具调用级执行日志目前不自动留存，A-02 必须显式落盘执行记录。

## 十一、规则体系（已接收自 D:\1\future-agi-agent\rules）

规则采用三层结构：

1. 通用基座 `SHARED_RULES.md`：底线是“真实、可追溯、不越权、不隐瞒、不伪造”。规定指令优先级、真实性、事实/推断/假设/未知/未验证五类区分、证据、权限、数据安全、跨 Agent 协作、冲突处理、状态真实性、审计记录、停止与升级。

2. 共享协议 `SHARED_PROTOCOL.md` v1.0.0（PROPOSED）：
   - 任务状态 10 态（CREATED→COMPLETED 等）。
   - 执行步骤状态 6 态（NOT_STARTED/SUCCEEDED/FAILED/NOT_EXECUTED/BLOCKED 等）。
   - 复核裁决 4 值：PASS / REJECT / BLOCKED / FAIL。
   - 权限等级 L0～L4。
   - 证据分类 E1～E5，完整性状态 VERIFIED/PARTIAL/UNVERIFIED/UNAVAILABLE。
   - 缺陷等级 S0～S4。
   - 定义 TASK.json / ANALYSIS.json / REVIEW.json / EVIDENCE / DISPUTE.json 的数据结构。
   - 返工最多 2 轮；正式争议机制；审计日志；Schema 正例、反例和 12 个工作流测试要求。

3. 角色规则：
   - Planner：`PLANNER_RULES.md`（缺失，待取）+ `PLANNER_ADDITIONAL_RULES.md`（PA-001～018）。
   - Analyst：`ANALYST_RULES.md`（缺失，待取）+ `ANALYST_ADDITIONAL_RULES.md`（AA-001～030）。
   - Reviewer：`REVIEWER_RULES.md`（R-RULE-001～012）+ `REVIEWER_ADDITIONAL_RULES.md`（RA-001～034）。

当前规则状态（据 `RULES_REVISION_REPORT.md`）：

- 8 份规则文件中 6 份已就位，`PLANNER_RULES.md`、`ANALYST_RULES.md` 待从项目完整版获取。
- 所有规则文件均为 PROPOSED（草案），需项目维护者批准后生效。
- 已修复 4 项一致性问题（N1～N4），状态定义、finding 的 impact 字段、验收条件结构已对齐。
- 下一步：生成 5 份 JSON Schema（task / analysis / review / evidence / dispute），再做正例、反例和 12 个工作流测试。

## 十二、已接收的完整角色包（来源：C:\Users\12437\Downloads）

### 1. Planner Agent 2.0

- `Planner_Agent_2.0_完整规范.docx`：角色定位、权限边界、专业能力、数据驱动同步机制、状态模型、标准工作流、8 类案例、验收与测试集。
- `Planner_Agent_2.0_配置与规范包.zip`：`SYSTEM_PROMPT.md`、`SKILL.md`、4 个任务模板、6 个 references、行为测试文件。
- 补齐此前缺失的 Planner 基础规则材料。

### 2. Data Analyst Agent V2.0

- `Data_Analyst_Agent_技术建设与运行规范_V2.0 (1).docx`：角色定位、七层技术架构、技术选型、Skill 体系、标准工作流、增量同步、协议、数据治理、案例库、验收体系。
- `Data_Analyst_Agent_V2.0_完整项目包.zip`：完整 Python 项目，含 `src/` 模块、7 个 `SKILL.md`、`protocols/` 与 JSON Schema、6 个案例、模板、测试、工作区目录。
- 补齐此前缺失的 Analyst 基础规则材料。

### 3. Reviewer Agent V3（Data Analysis）

- `Reviewer_Agent_V3_Data_Analysis.zip`：`01_SYSTEM_PROMPT.md`、`02_SKILL.md`、`03_REVIEW_INPUT.schema.json`、`04_REVIEW_RESULT.schema.json`、`05_CASE_LIBRARY.md`、`06_AUDIT_CHECKLIST.md`、`07_TECH_STACK.md`、`08_INITIALIZATION_MESSAGE.md`、示例输入和期望输出。

### 状态更新

- P/A 基础规则缺口已由上述包补齐。
- 三个包已解压入库，按“一个 Agent 一个文件夹”汇总。
- 下一步：以各 Agent 文件夹中的 SYSTEM_PROMPT / SKILL / JSON Schema 作为实现基线，开始落地。

## 十三、统一目录结构

```text
future-agi-agent/
├── agents/
│   ├── planner/    # Planner 2.0：SYSTEM_PROMPT、SKILL、模板、references、测试、附加规则、完整规范 docx
│   ├── analyst/    # Data Analyst 2.0：src 源码、skills、protocols/schema、cases、templates、tests、附加规则、规范 docx
│   └── reviewer/   # Reviewer 3.0：SYSTEM_PROMPT、SKILL、输入/输出 Schema、案例库、审计清单、基础+附加规则
├── shared/
│   ├── SHARED_RULES.md
│   ├── SHARED_PROTOCOL.md
│   └── RULES_REVISION_REPORT.md
├── agent.py        # 单 Agent 引擎
├── multi_agent.py  # 三角色协作初版
├── main.py         # 命令行入口
├── selftest.py     # 本地自检
├── PLAN.md
└── README.md
```

## 十四、升级后的演示目标与预期效果

### 新目标

把三角色做成“证据优先的数据分析系统”，演示在脏数据和错误结论面前，走完完整闭环：

```text
口径决策 → 质量处理 → 指标计算 → 独立复核 → 打回修正 → 带证据通过
```

不再演示“干净 CSV 求和”，而是演示“三个角色各自发挥真实作用”。

### 可验收的具体目标

1. Planner：从模糊业务问题产出任务书，明确指标口径（含税/去重/时间窗/除零）、数据授权、验收标准。
2. Analyst：处理脏数据（缺失、重复、单位混用、JOIN 行数放大），按口径计算，留下证据（哈希、日志、数据预览、复现命令）。
3. Reviewer：至少发现一类典型错误（口径错/证据不足/图表误导），打回；Analyst 修正后复核通过。
4. 全程可追踪：Trace 展示 规划 → 分析 → 复核 → 返工 → 通过。
5. 防幻觉：证据不足时明确“无法确认”，绝不编造。

### 预期效果

观众在 2–3 分钟 demo 里能看到：

- 输入一句业务问题，Planner 输出任务书（口径和验收）。
- Analyst 报告数据质量问题（例如发现 N 条单位混用、M 条重复、JOIN 后行数变化）。
- 第一版结论被 Reviewer 打回，并指出具体错误和证据编号。
- 返工后通过，最终回答带数字依据和证据编号。
- 结束时展示 Trace，后续接入 Future AGI 的 evaluate 通过率。

### 对应比赛评分

- 真实问题与价值：解决“数据结论不可信”这一真实问题。
- 能现场运行：端到端真实执行，不剪辑。
- 不幻觉：Reviewer 打回 + 证据引用。
- Agent 设计：三角色分工、权限、证据链。
- 加分：Trace + Evals。
