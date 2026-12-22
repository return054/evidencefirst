import { useEffect, useRef, useState } from "react";
import {
  Button,
  Card,
  Col,
  Collapse,
  Drawer,
  Row,
  Segmented,
  Select,
  Space,
  Statistic,
  Switch,
  Tag,
  Timeline,
  Typography,
} from "antd";
import * as echarts from "echarts";
import { streamRun, uploadCsv } from "../services/api";
import type { LogEvent, ResultEvent, StepEvent, StepName } from "../types";

const { Title, Text } = Typography;

const QUESTION = "2026年11月净销售额是多少？环比10月增长多少？哪些数据质量问题会影响这个结论？";

interface Node {
  key: string;
  step: StepName;
  round: number;
  label: string;
  status: "running" | "done";
  decision?: string;
}

const STEP_LABEL: Record<StepName, string> = {
  planner: "Planner · 确认统计口径",
  analyst: "Analyst · 数据分析",
  reviewer: "Reviewer · 独立复核",
};

function decisionColor(d?: string) {
  if (d === "PASS") return "green";
  if (d === "REJECT") return "red";
  if (d === "BLOCKED") return "purple";
  return "blue";
}

export default function AnalysisConsole() {
  const [mode, setMode] = useState<"user" | "review">("user");
  const [caseName, setCaseName] = useState("small");
  const [naive, setNaive] = useState(false);
  const [running, setRunning] = useState(false);
  const [nodes, setNodes] = useState<Node[]>([]);
  const [logs, setLogs] = useState<LogEvent[]>([]);
  const [result, setResult] = useState<ResultEvent | null>(null);
  const [uploadId, setUploadId] = useState<string | undefined>();
  const [drawer, setDrawer] = useState<{ title: string; content: unknown } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const decision = result?.review?.decision;

  async function run() {
    if (caseName === "upload" && !uploadId) {
      setLogs([{ text: "请先上传 CSV 数据", tag: "warn" }]);
      return;
    }
    setRunning(true);
    setResult(null);
    setNodes([]);
    setLogs([{ text: `开始运行：${caseName}`, tag: "info" }]);
    try {
      await streamRun(
        { question: QUESTION, caseName, naive, uploadId },
        {
          step: (e: StepEvent) => {
            const key = `${e.step}-${e.round ?? 0}`;
            if (e.status === "running") {
              setNodes((prev) => [
                ...prev,
                { key, step: e.step, round: e.round ?? 0, label: e.label || STEP_LABEL[e.step], status: "running" },
              ]);
            } else {
              setNodes((prev) =>
                prev.map((n) => (n.key === key ? { ...n, status: "done", decision: e.decision, label: e.label || n.label } : n)),
              );
            }
          },
          log: (e: LogEvent) => setLogs((prev) => [...prev, e]),
          result: (r: ResultEvent) => setResult(r),
          error: (e) => setLogs((prev) => [...prev, { text: `错误：${e.message}`, tag: "err" }]),
          done: () => setRunning(false),
        },
      );
    } catch (err) {
      setLogs((prev) => [...prev, { text: `运行失败：${String(err)}`, tag: "err" }]);
      setRunning(false);
    }
  }

  async function handleUpload(files: FileList | null) {
    if (!files || !files.length) return;
    const payload: Record<string, string> = {};
    for (const f of Array.from(files)) payload[f.name] = await f.text();
    try {
      const data = await uploadCsv(payload);
      setUploadId(data.case_id);
      setCaseName("upload");
      setLogs([{ text: `已上传：${data.files.join("，")}`, tag: "ok" }]);
    } catch (err) {
      setLogs([{ text: `上传失败：${String(err)}`, tag: "err" }]);
    }
  }

  useEffect(() => {
    const analysis = result?.analysis;
    if (!analysis) return;
    const charts: echarts.ECharts[] = [];
    const mk = (id: string, option: echarts.EChartsOption) => {
      const el = document.getElementById(id);
      if (!el) return;
      const c = echarts.init(el);
      c.setOption(option);
      charts.push(c);
    };
    const m = analysis.reconciliation?.metrics || {};
    if (m.net_oct != null && m.net_nov != null) {
      mk("chart-monthly", {
        grid: { left: 50, right: 16, top: 30, bottom: 28 },
        xAxis: { type: "category", data: ["10月", "11月"], axisLabel: { color: "#8fa5c8" } },
        yAxis: { type: "value", axisLabel: { color: "#8fa5c8" }, splitLine: { lineStyle: { color: "#1b2940" } } },
        series: [
          {
            type: "bar",
            data: [m.net_oct, m.net_nov],
            itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] },
            label: { show: true, position: "top", color: "#dbe6f7" },
          },
        ],
      });
    }
    const qc = analysis.reconciliation?.quality_counts || {};
    const dedup = analysis.reconciliation?.dedup || {};
    const qRows: Array<[string, number]> = ([
      ["重复订单", dedup.duplicate_order_ids || 0],
      ["缺失支付时间", qc.missing_payment_all || 0],
      ["单位混用", qc.fen_items || 0],
      ["缺失商品引用", qc.missing_products || 0],
      ["重复商品ID", qc.duplicate_products || 0],
      ["一单多退款", qc.multi_refund_orders || 0],
      ["孤儿明细", qc.orphan_items || 0],
      ["取消订单", qc.cancelled_nov || 0],
    ] as Array<[string, number]>).filter(([, v]) => v > 0);
    if (qRows.length) {
      mk("chart-quality", {
        grid: { left: 110, right: 40, top: 16, bottom: 24 },
        xAxis: { type: "value", axisLabel: { color: "#8fa5c8" }, splitLine: { lineStyle: { color: "#1b2940" } } },
        yAxis: { type: "category", data: qRows.map(([k]) => k).reverse(), axisLabel: { color: "#8fa5c8" } },
        series: [{ type: "bar", data: qRows.map(([, v]) => v).reverse(), itemStyle: { color: "#a78bfa", borderRadius: [0, 4, 4, 0] } }],
      });
    }
    const cats = (analysis.category_breakdown || []).slice(0, 8);
    if (cats.length) {
      mk("chart-category", {
        tooltip: { trigger: "axis" },
        grid: { left: 110, right: 40, top: 16, bottom: 24 },
        xAxis: { type: "value", axisLabel: { color: "#8fa5c8" }, splitLine: { lineStyle: { color: "#1b2940" } } },
        yAxis: { type: "category", data: cats.map((c) => c.category).reverse(), axisLabel: { color: "#8fa5c8" } },
        series: [{ type: "bar", data: cats.map((c) => c.sales).reverse(), itemStyle: { color: "#22d3ee", borderRadius: [0, 4, 4, 0] } }],
      });
    }
    return () => charts.forEach((c) => c.dispose());
  }, [result]);

  const verdictTag =
    decision === "PASS" ? <Tag color="green">PASSED</Tag> :
    decision === "REJECT" ? <Tag color="red">REJECTED</Tag> :
    decision === "BLOCKED" ? <Tag color="purple">BLOCKED</Tag> :
    running ? <Tag color="gold">RUNNING</Tag> : <Tag color="blue">READY</Tag>;

  return (
    <div className="console">
      <div className="console-toolbar">
        <div>
          <Title level={4} style={{ margin: 0 }}>Analysis Console</Title>
          <Text type="secondary">证据优先的数据分析与独立质量审查</Text>
        </div>
        <Space wrap>
          <Segmented
            value={mode}
            onChange={(v) => setMode(v as "user" | "review")}
            options={[
              { label: "普通视图", value: "user" },
              { label: "审查视图", value: "review" },
            ]}
          />
          <Select
            value={caseName}
            onChange={(v) => setCaseName(v)}
            style={{ width: 160 }}
            options={[
              { label: "小案例 · PASS", value: "small" },
              { label: "大案例 · 规模", value: "large" },
              { label: "上传数据", value: "upload" },
            ]}
          />
          <Space size={4}>
            <Text type="secondary">故障注入</Text>
            <Switch checked={naive} onChange={setNaive} />
          </Space>
          <input ref={fileRef} type="file" multiple accept=".csv" style={{ display: "none" }} onChange={(e) => handleUpload(e.target.files)} />
          <Button onClick={() => fileRef.current?.click()}>上传CSV</Button>
          <Button type="primary" loading={running} onClick={run}>运行</Button>
        </Space>
      </div>

      <div className="console-verdict">
        {verdictTag}
        <Text style={{ marginLeft: 8 }}>
          {decision === "PASS" ? "已通过独立复核，结论可信" : decision === "BLOCKED" ? "证据不足，拒绝背书" : running ? "正在执行三 Agent 协作…" : "选择数据集并运行分析"}
        </Text>
      </div>

      <Row gutter={12}>
        <Col span={14}>
          <Card title="Agent 工作区" size="small">
            <Timeline
              items={nodes.map((n) => ({
                color: n.status === "running" ? "gold" : n.decision === "REJECT" ? "red" : "green",
                children: (
                  <div key={n.key}>
                    <Space>
                      <Text strong>{n.label}</Text>
                      {n.status === "running" ? <Tag color="gold">RUNNING</Tag> : n.decision ? <Tag color={decisionColor(n.decision)}>{n.decision}</Tag> : <Tag color="green">DONE</Tag>}
                    </Space>
                    {mode === "review" && n.status === "done" && <Text type="secondary" style={{ display: "block" }}>round {n.round}</Text>}
                  </div>
                ),
              }))}
            />
            {mode === "review" && result && (
              <Collapse
                size="small"
                items={[
                  { key: "task", label: "Planner 任务书", children: <pre className="json">{JSON.stringify(result.task, null, 2)}</pre> },
                  { key: "analysis", label: "Analyst 分析", children: <pre className="json">{JSON.stringify(result.analysis, null, 2)}</pre> },
                  { key: "review", label: "Reviewer 裁决", children: <pre className="json">{JSON.stringify(result.review, null, 2)}</pre> },
                ]}
              />
            )}
          </Card>
        </Col>

        <Col span={10}>
          <Row gutter={[8, 8]}>
            {[
              ["净销售额", "net"],
              ["环比增长", "mom"],
              ["订单量", "orders"],
              ["退款额", "refund"],
            ].map(([label]) => (
              <Col span={12} key={label}>
                <Card size="small">
                  <Statistic title={label} value={metricValue(result, label)} suffix="" />
                </Card>
              </Col>
            ))}
          </Row>
          <Card size="small" title="数据质量 · 分布" style={{ marginTop: 12 }}>
            <div id="chart-quality" style={{ height: 240 }} />
          </Card>
        </Col>
      </Row>

      <Row gutter={12} style={{ marginTop: 12 }}>
        <Col span={12}>
          <Card size="small" title="月度净销售额对比">
            <div id="chart-monthly" style={{ height: 240 }} />
          </Card>
        </Col>
        <Col span={12}>
          <Card size="small" title="11月分品类销售">
            <div id="chart-category" style={{ height: 240 }} />
          </Card>
        </Col>
      </Row>

      <Card size="small" title="审计轨迹" style={{ marginTop: 12 }}>
        <div className="audit">
          {logs.map((l, i) => (
            <div key={i} className={`audit-line ${l.tag || "info"}`}>{l.text}</div>
          ))}
        </div>
      </Card>

      <Drawer
        title={drawer?.title}
        open={!!drawer}
        onClose={() => setDrawer(null)}
        width={720}
      >
        {drawer && <pre className="json">{JSON.stringify(drawer.content, null, 2)}</pre>}
      </Drawer>
    </div>
  );
}

function metricValue(result: ResultEvent | null, label: string): string {
  const findings = result?.analysis?.findings || [];
  const f = findings.find((x) => x.title === label);
  if (!f) return "—";
  const m = f.description.match(/[-0-9]+(\.[0-9]+)?%?/);
  return m ? m[0] : f.description;
}
