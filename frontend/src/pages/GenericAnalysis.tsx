import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button, Card, Col, Descriptions, Input, Row, Select, Spin, Table, Tag, Typography } from "antd";
import { genericAnalyze, genericSamples } from "../services/api";

const { TextArea } = Input;
const { Text } = Typography;

export default function GenericAnalysis() {
  const samples = useQuery({ queryKey: ["generic-samples"], queryFn: genericSamples });
  const [gid, setGid] = useState("samples");
  const [file, setFile] = useState<string | undefined>("environment_monitoring_1000.csv");
  const [question, setQuestion] = useState("哪个站点噪声最高？");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState("");

  async function run() {
    if (!file) {
      setError("请先选择文件");
      return;
    }
    setLoading(true);
    setError("");
    setResult(null);
    try {
      setResult(await genericAnalyze(gid, file, question));
    } catch (err) {
      setError(String(err));
    } finally {
      setLoading(false);
    }
  }

  const plan = (result?.plan || {}) as Record<string, any>;
  const outcome = (result?.outcome || {}) as Record<string, any>;
  const verdict = (result?.verdict || {}) as Record<string, any>;
  const results = (outcome.results || []) as Array<Record<string, any>>;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <Card size="small" title="通用数据分析 · 提问出结论">
        <Row gutter={12} align="middle">
          <Col span={5}>
            <Select
              style={{ width: "100%" }}
              value={gid}
              onChange={(v) => { setGid(v); setFile(undefined); }}
              options={[{ label: "内置样例", value: "samples" }]}
            />
          </Col>
          <Col span={7}>
            <Select
              style={{ width: "100%" }}
              placeholder="选择文件"
              value={file}
              onChange={setFile}
              options={(samples.data?.samples || []).map((f) => ({ label: f, value: f }))}
            />
          </Col>
          <Col span={9}>
            <TextArea value={question} onChange={(e) => setQuestion(e.target.value)} autoSize={{ minRows: 1, maxRows: 3 }} />
          </Col>
          <Col span={3}>
            <Button type="primary" loading={loading} onClick={run} block>分析</Button>
          </Col>
        </Row>
      </Card>

      {error && <Card size="small"><Text type="danger">{error}</Text></Card>}
      {loading && (
        <Card size="small">
          <Spin tip="正在规划、计算与复核…" />
        </Card>
      )}

      {result && (
        <>
          <Card
            size="small"
            title="分析结论报告"
            extra={verdict.decision ? <Tag color={verdict.decision === "PASS" ? "green" : "purple"}>{verdict.decision}</Tag> : null}
          >
            <div style={{ whiteSpace: "pre-wrap", lineHeight: 1.7 }}>{verdict.report || outcome.conclusion_draft}</div>
          </Card>
          <Row gutter={12}>
            <Col span={12}>
              <Card size="small" title="执行计划">
                <Descriptions size="small" column={1}>
                  <Descriptions.Item label="分析类型">{plan.analysis_type}</Descriptions.Item>
                  <Descriptions.Item label="分组列">{plan.group_by || "—"}</Descriptions.Item>
                  <Descriptions.Item label="指标">{JSON.stringify(plan.metric)}</Descriptions.Item>
                  <Descriptions.Item label="聚合">{plan.aggregation || "—"}</Descriptions.Item>
                </Descriptions>
              </Card>
            </Col>
            <Col span={12}>
              <Card size="small" title="计算结果">
                <Table
                  size="small"
                  rowKey={(_row, i) => String(i)}
                  dataSource={results}
                  pagination={{ pageSize: 8 }}
                  columns={Object.keys(results[0] || {}).map((k) => ({ title: k, dataIndex: k }))}
                />
              </Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
