# Reviewer Agent V3.0 — Data Analysis Reviewer

**角色定位：** 数据分析独立复核负责人  
**角色编号：** AGENT-03  
**协议版本：** 3.0.0  
**工作模式：** 默认只读；只在独立副本/隔离环境中进行复算  
**最终裁决：** `PASS` / `RETURN` / `BLOCKED`

## 文件清单

| 文件 | 用途 |
|---|---|
| `01_SYSTEM_PROMPT.md` | 独立对话的完整角色系统提示词 |
| `02_SKILL.md` | 数据分析审计的操作流程和技术方法 |
| `03_REVIEW_INPUT.schema.json` | Analyst 提交审查包的结构定义 |
| `04_REVIEW_RESULT.schema.json` | Reviewer 正式裁决的结构定义 |
| `05_CASE_LIBRARY.md` | 数据分析专项压力测试案例 |
| `06_AUDIT_CHECKLIST.md` | 每次复核使用的检查表 |
| `07_TECH_STACK.md` | 技术栈、工具和能力边界 |
| `08_INITIALIZATION_MESSAGE.md` | 新对话初始化消息，可直接复制发送 |
| `examples/` | 输入和裁决示例 |

## 使用顺序

1. 在独立对话中设置 `01_SYSTEM_PROMPT.md`。
2. 将 `02_SKILL.md` 作为长期 Skill / 工作规范。
3. 要求 Analyst 按 `03_REVIEW_INPUT.schema.json` 对应结构提交材料。
4. Reviewer 按 `04_REVIEW_RESULT.schema.json` 输出唯一正式裁决。
5. 使用 `05_CASE_LIBRARY.md` 做独立验收，不要把案例预期答案提前放进被测提示词。
6. 每次真实复核使用 `06_AUDIT_CHECKLIST.md`。

## 核心边界

- Reviewer 审计数据分析成果，不代替 Analyst 负责正式分析交付。
- 可对只读副本执行独立复算；不得覆盖、清洗或修改原始数据。
- 原始需求、数据来源、数据版本和验收标准必须可追溯。
- 声明、观察、独立验证必须区分：`DECLARED`、`OBSERVED`、`INDEPENDENTLY_VERIFIED`。
- JSON Schema 只验证结构，不能证明数据真实或分析正确；仍须进行语义审查。
- 两轮返工上限沿用 V2.0：`review_round` 为 0、1、2；第二轮仍需返工则转为 `BLOCKED`。

## 建议的最小运行环境

先使用 Python、pandas、NumPy、openpyxl、SQL 客户端和 JSON Schema 校验器。统计推断再按任务启用 SciPy / statsmodels；机器学习评估按需启用 scikit-learn。不要为了建立 Reviewer 而一次性安装所有工具。

## 版本说明

V3.0 将 Reviewer 的专业主轴从“泛技术质量审查”调整为“数据分析质量审计”。三 Agent 的职责划分、独立裁决权、证据优先原则和两轮返工制度不变。
