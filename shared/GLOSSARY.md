# 统一术语表（Canonical Glossary）

本表是三角色协作的唯一正典。各 Agent 包内原有的局部术语必须按本表映射后写入协议文件。

## 1. 复核裁决

| 正典 | 含义 | Planner 2.0 | Analyst 2.0 | Reviewer 3.0 |
|---|---|---|---|---|
| PASS | 通过，放行 | PASS | APPROVED | PASS / overall_status=APPROVED |
| REJECT | 可修复，退回返工 | FAIL（需区分） | REVISION_REQUIRED / REVIEW_REJECTED | RETURN / overall_status=NEEDS_REVISION |
| BLOCKED | 缺证据/权限/条件，暂不能裁决 | BLOCKED | BLOCKED_PERMISSION / BLOCKED_DEPENDENCY / INSUFFICIENT_DATA | BLOCKED |
| FAIL | 重大违规或核心目标未达成 | FAIL | FAILED | 无对应，按 BLOCKED 或升级处理 |

## 2. 任务状态

正典：`CREATED / PLANNED / READY / RUNNING / ANALYSIS_SUBMITTED / UNDER_REVIEW / REWORK_REQUIRED / COMPLETED / BLOCKED / CANCELLED`

Planner 2.0 映射：`DRAFT→CREATED`、`NEED_CLARIFICATION→BLOCKED`、`NEED_USER_APPROVAL→BLOCKED`、`BLOCKED→BLOCKED`、`READY_FOR_ANALYSIS→READY`、`SUPERSEDED→新版本替代`。

Analyst 2.0 映射：`RECEIVED/ACCEPTED→RUNNING`、`COMPLETED_PENDING_REVIEW→ANALYSIS_SUBMITTED`、`REVISION_REQUIRED/REVIEW_REJECTED→REWORK_REQUIRED`、`APPROVED→COMPLETED`、`FAILED→BLOCKED`。

## 3. 执行步骤状态

正典：`NOT_STARTED / RUNNING / SUCCEEDED / FAILED / NOT_EXECUTED / BLOCKED`

Planner 执行状态映射：`IN_PROGRESS→RUNNING`；`SUBMITTED` 不自动等于 `SUCCEEDED`，必须有证据后才可标 `SUCCEEDED`；`PASS/FAIL/BLOCKED/NOT_EXECUTED` 按对应正典使用。

## 4. 证据分类

| 正典 | 含义 |
|---|---|
| E1 | 原始证据 |
| E2 | 可重复验证的实验结果 |
| E3 | 官方或可信第三方资料 |
| E4 | 基于既有证据的推断 |
| E5 | 尚未核实的信息 |

完整性状态：`VERIFIED / PARTIAL / UNVERIFIED / UNAVAILABLE`

Analyst claim types 映射：`FACT→E1/E3`、`INFERENCE→E4`、`HYPOTHESIS→E5`、`UNKNOWN→E5`、`CONFLICT→冲突标记`、`NOT_TESTED→NOT_EXECUTED`。

Reviewer 验证层级映射：`DECLARED→UNVERIFIED`、`OBSERVED→PARTIAL/VERIFIED（按证据充分性）`、`INDEPENDENTLY_VERIFIED→VERIFIED`。

## 5. 缺陷等级

| 正典 | 名称 | Reviewer 3.0 | Analyst data-audit |
|---|---|---|---|
| S0 | Critical | P0 | CRITICAL |
| S1 | High | P1 | MAJOR（核心） |
| S2 | Medium | P2 | MAJOR（一般） |
| S3 | Low | P3 | MINOR |
| S4 | Observation | 无 | OBSERVATION |

## 6. 信息可信度

统一为：`FACT / REPORTED / VERIFIED / ASSUMPTION / UNKNOWN / CONSTRAINT / AUTHORIZATION`

- `REPORTED` 表示执行者自述，未独立复核；`VERIFIED` 必须有 Review 或独立证据支持。
- 禁止把 `REPORTED` 自动升级为 `VERIFIED`。

## 7. 协议与版本

- 协作协议正典：`SHARED_PROTOCOL.md`，版本 `1.0.0`。
- 各 Agent 包自身版本：Planner 2.0、Analyst 2.0、Reviewer 3.0，仅标识包内容版本，不改变协作协议版本。
- 协议文件中 `protocol_version` 统一写 `1.0.0`；Reviewer 3.0 原 Schema 中的 `3.0.0` 一律替换为 `1.0.0`。
