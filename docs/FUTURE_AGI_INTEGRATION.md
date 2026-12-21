# Future AGI 接入说明

比赛硬性要求：每份提交必须用 Future AGI 来 evaluate、guard 或 observe 自己的 Agent。
本项目采用 **evaluate + observe** 两条路径。

## 1. 本项目对外的 Agent 入口

三 Agent 工作流已包装成 OpenAI 兼容的 HTTP 服务：

- 端点：`POST /v1/chat/completions`（另有别名 `POST /chat`）
- 健康检查：`GET /health`
- 入口文件：`app.py`
- 容器定义：`Dockerfile`（根目录）

服务读取环境变量 `DEEPSEEK_API_KEY`（必须）、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL`。
如果消息命中业务案例问题（例如包含“净销售额”或 “net sales”），走业务案例路径
（Planner 带业务规则 → Analyst 正确计算 → Reviewer 独立复核 → 决策报告）；其余问题走通用三 Agent 编排。

本地启动：

```powershell
pip install -r requirements.txt
$env:DEEPSEEK_API_KEY = "sk-..."
uvicorn app:app --host 0.0.0.0 --port 8000
```

容器启动：

```bash
docker build -t evidencefirst .
docker run --rm -p 8000:8000 -e DEEPSEEK_API_KEY=sk-... evidencefirst
```

## 2. 在 Future AGI 平台接入（evaluate 的载体）

参考官方教程 `docs.futureagi.com/docs/cookbook/environments/http-endpoint-chat`。

1. 打开 app.futureagi.com → Agents → Create agents → Connect agents。
2. 选 **Code** 标签，从 GitHub 粘贴本项目公开仓库（或 Browse folder 上传本目录压缩包）。
3. 等待读取，确认检测到的入口文件为 `app.py`、端点为 `POST /v1/chat/completions`。
4. 在 Environment values 填入 `DEEPSEEK_API_KEY`，其余保持默认。
5. 运行 Preflight，确认后 Connect agent。
6. Build environment 时，在 **Additional egress domains** 中加入 `api.deepseek.com`
   （沙箱默认阻断除白名单外的外联域名）。

## 3. evaluate：40 案例小测试集

把 `tests/reviewer_case_manifest.json`（40 个 Reviewer 案例）导入 Evals 作为小测试集：
每个案例的输入是分析报告与期望裁决，期望值为 `REJECT` / `PASS` / `BLOCKED`。
离线自测可直接跑：

```powershell
python tests/reviewer_selftest.py
python tests/analyst_selftest.py
python tests/planner_selftest.py
```

跑分后导出 Faithfulness / Hallucination / 通过率截图，作为提交附件。

## 4. observe：Trace 回放

每次运行都会落盘 trace：

- 业务案例：`workspace/runs/business_case_*.trace.jsonl`
- 通用编排：`workspace/runs/run_*.trace.jsonl`

把 trace 导入 Future AGI 的 Observe / TraceAI，展示 Planner → Analyst → Reviewer 三步过程，
并录制一次 `--naive-demo` 的“发现缺陷并修复”对比：

```powershell
python run_business_case.py --naive-demo
```

注意：`--naive-demo` 是预声明的受控故障注入，只用于演示 Reviewer 的独立打回与返工闭环。

## 5. 尚未完成（需平台凭据）

- Future AGI 账号 / Workspace 的 Agents、Environments 编辑权限。
- 在平台实际创建 Agent、Build environment、Run simulation、导出 eval 结果截图。

拿到凭据后按第 2–4 节执行即可，代码侧无需再改动。
