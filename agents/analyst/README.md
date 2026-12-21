# Data Analyst Agent V2.0

**定位：数据分析执行负责人**  
版本：2.0.0  
状态：可运行的轻量起步包（Starter Kit）

本项目把 Data Analyst Agent 的角色规范、专业 Skills、任务/报告协议、数据处理执行框架、增量差异识别、样例数据和自动化测试放在一个可维护的目录中。

## 1. 项目能做什么

- 读取 CSV、JSON、JSONL；安装 `openpyxl` 后读取 XLSX/XLSM。
- 生成字段画像、空值/重复值统计和基础数据质量信息。
- 在不覆盖原始数据的前提下进行保守清洗。
- 计算数值字段描述统计和分组聚合。
- 对比新旧数据，识别新增、修改、删除和未变化记录。
- 将同步结果写入 SQLite；默认不物理删除历史记录。
- 输出 JSON、Markdown 报告和执行日志。
- 用 Python 标准库 `unittest` 执行核心测试。

## 2. 明确不包含的能力

本项目不是已经连接到某个大语言模型的完整 Agent Runtime；不会自动获得浏览器、云端模型、Trae、DSH 或其他应用权限。System Prompt 和 Skills 是行为规范，`src/data_analyst` 是可运行的数据处理工具层。要让对话 Agent 真正调用这些函数，仍需在对应 Host/Runtime 中配置工具适配器。

本包不包含真实业务数据，不会声称已经分析过用户电脑上的文件。`cases/` 中的数据均为模拟数据。

## 3. 环境要求

- Python 3.10 或更高版本（推荐 3.12）
- Windows 11 / PowerShell 可用
- 核心模块仅依赖 Python 标准库
- Excel：可选安装 `openpyxl`
- PNG 图表：可选安装 `matplotlib`

## 4. 快速开始（Windows PowerShell）

```powershell
cd Data_Analyst_Agent_V2.0
python --version
python -m unittest discover -s tests -v
```

查看 CSV 数据画像：

```powershell
python -m data_analyst profile cases/DA-002-inventory/data/inventory_v1.csv --output workspace/reports/inventory_profile.json
```

执行销售汇总：

```powershell
python -m data_analyst analyze cases/DA-001-sales/data/sales_sample.csv --group-by product --value-field amount --operation sum --output workspace/reports/sales_by_product.json
```

对比库存新旧版本：

```powershell
python -m data_analyst compare cases/DA-002-inventory/data/inventory_v1.csv cases/DA-002-inventory/data/inventory_v2.csv --key-field sku --output workspace/reports/inventory_delta.json
```

写入 SQLite（UPSERT）：

```powershell
python -m data_analyst sync cases/DA-002-inventory/data/inventory_v2.csv --db workspace/data_analyst.db --dataset-id inventory --key-field sku
```

读取 XLSX 前安装：

```powershell
python -m pip install -r requirements-excel.txt
```

生成 PNG 图表前安装：

```powershell
python -m pip install -r requirements-charts.txt
```

## 5. 项目目录

```text
prompts/       独立对话系统提示词
skills/        一个主 Skill + 六个专业 Skill
protocols/     输入、输出和数据质量协议及 JSON Schema
templates/     任务书、数据字典、日志、证据、报告模板
src/           可运行的数据处理引擎和 CLI
tests/         自动化测试
cases/         六个模拟实战案例和样例数据
workspace/     本地运行产物目录（默认不纳入版本控制）
docs/          技术说明和已生成 Word 规范
```

## 6. 安全与数据保护

1. 原始文件默认只读；清洗结果写入单独输出文件。
2. 不自动将空值变成 0，不自动删除异常值。
3. `compare` 只报告变化，不修改数据。
4. `sync` 使用 SQLite 事务；默认 UPSERT，不物理删除旧记录。
5. 批次中的主键重复会报错，避免静默覆盖。
6. 用户未提供明确业务口径时，不自行创造指标定义。
7. 生产数据、个人信息和敏感字段应在进入 Agent 前完成授权和必要脱敏。

## 7. 建议使用流程

Planner 发布 `templates/task_request.md` → Data Analyst 完成准入检查 → 画像 → 质量检查 → 清洗副本 → 分析 → 同步（如适用）→ 生成报告和证据清单 → Reviewer 按协议独立复核。

## 8. 当前实现边界

- 核心 CLI 和引擎是本地可运行的基础实现，不等于企业级数据平台。
- 当前同步引擎按指定主键进行记录级比较；复杂 Slowly Changing Dimension、并发数据管道、分布式调度不在本版本范围内。
- 图表 Skill 给出绘制规范；可选绘图模块提供基础 PNG 绘图，不自动生成完整 BI 仪表板。
- 对 Excel 公式单元格，openpyxl 的 `data_only=True` 读取的是文件中已缓存的计算值；若缓存不存在，需用 Excel/WPS 重新计算并保存后再分析。

## 9. 版本与变更

V2.0.0：建立数据分析专用角色、Skill、协议、轻量执行引擎、SQLite 增量同步、案例库和测试基线。
