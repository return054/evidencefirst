import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button, Card, Col, Descriptions, Empty, Row, Select, Statistic, Table, Tag, message } from "antd";
import * as echarts from "echarts";
import { genericFiles, genericProfile, genericSamples, genericUpload } from "../services/api";

const TYPE_COLOR: Record<string, string> = {
  numeric: "#38bdf8",
  date: "#a78bfa",
  id: "#22d3ee",
  categorical: "#34d399",
  text: "#fbbf24",
  empty: "#6d7f9f",
};

export default function GenericProfiler() {
  const samples = useQuery({ queryKey: ["generic-samples"], queryFn: genericSamples });
  const [sourceId, setSourceId] = useState<string>("samples");
  const [files, setFiles] = useState<string[]>([]);
  const [file, setFile] = useState<string | undefined>();
  const [uploaded, setUploaded] = useState<Array<{ id: string; label: string }>>([]);
  const profile = useQuery({
    queryKey: ["generic-profile", sourceId, file],
    queryFn: () => genericProfile(sourceId, file!),
    enabled: !!file,
  });
  const fileRef = useRef<HTMLInputElement>(null);
  const typeChartRef = useRef<HTMLDivElement>(null);
  const [messageApi, contextHolder] = message.useMessage();

  useEffect(() => {
    if (sourceId === "samples") {
      setFiles(samples.data?.samples || []);
      setFile((f) => f || samples.data?.samples?.[0]);
    } else {
      genericFiles(sourceId).then((d) => {
        setFiles(d.files);
        setFile(d.files[0]);
      });
    }
  }, [sourceId, samples.data]);

  useEffect(() => {
    const p = profile.data;
    if (!p || !typeChartRef.current) return;
    const counts: Record<string, number> = {};
    for (const c of p.column_profiles || []) counts[c.type] = (counts[c.type] || 0) + 1;
    const chart = echarts.init(typeChartRef.current);
    chart.setOption({
      tooltip: { trigger: "item" },
      series: [
        {
          type: "pie",
          radius: ["45%", "72%"],
          data: Object.entries(counts).map(([name, value]) => ({ name, value, itemStyle: { color: TYPE_COLOR[name] } })),
          label: { color: "#dbe6f7" },
        },
      ],
    });
    return () => chart.dispose();
  }, [profile.data]);

  async function onUpload(list: FileList | null) {
    if (!list || !list.length) return;
    const payload: Record<string, string> = {};
    for (const f of Array.from(list)) payload[f.name] = await f.text();
    try {
      const data = await genericUpload(payload);
      setUploaded((prev) => [...prev.filter((u) => u.id !== data.id), { id: data.id, label: `上传数据 ${data.id.slice(0, 6)}` }]);
      setSourceId(data.id);
      setFiles(data.files);
      setFile(data.files[0]);
      messageApi.success(`已上传 ${data.files.length} 个文件`);
    } catch (err) {
      messageApi.error(`上传失败：${String(err)}`);
    }
  }

  const p = (profile.data || {}) as Record<string, any>;
  const cols = (p.column_profiles || []) as Array<Record<string, any>>;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {contextHolder}
      <Card size="small" className="glass-card">
        <Row gutter={12} align="middle">
          <Col>
            <Select
              style={{ width: 240 }}
              value={sourceId}
              onChange={(v) => {
                setSourceId(v);
                setFile(undefined);
              }}
              options={[{ label: "内置样例", value: "samples" }, ...uploaded.map((u) => ({ label: u.label, value: u.id }))]}
            />
          </Col>
          <Col>
            <Select
              style={{ width: 280 }}
              placeholder="选择文件"
              value={file}
              onChange={setFile}
              options={files.map((f) => ({ label: f, value: f }))}
            />
          </Col>
          <Col>
            <input ref={fileRef} type="file" multiple accept=".csv" style={{ display: "none" }} onChange={(e) => onUpload(e.target.files)} />
            <Button onClick={() => fileRef.current?.click()}>上传任意 CSV</Button>
          </Col>
        </Row>
      </Card>

      {!file ? (
        <Card size="small" className="glass-card"><Empty description="选择或上传一个 CSV 文件" /></Card>
      ) : (
        <>
          <Row gutter={12}>
            {[
              ["总行数", p.rows],
              ["字段数", (p.columns || []).length],
              ["重复行", p.duplicate_rows],
            ].map(([label, value]) => (
              <Col span={8} key={String(label)}>
                <Card size="small" className="glass-card"><Statistic title={label} value={Number(value || 0)} /></Card>
              </Col>
            ))}
          </Row>
          <Row gutter={12}>
            <Col span={12}>
              <Card size="small" title="列类型分布" className="glass-card">
                <div ref={typeChartRef} style={{ height: 240 }} />
              </Card>
            </Col>
            <Col span={12}>
              <Card size="small" title="文件指纹" className="glass-card">
                <Descriptions size="small" column={1}>
                  <Descriptions.Item label="SHA-256">{(p.sha256 || "").slice(0, 24)}…</Descriptions.Item>
                </Descriptions>
              </Card>
            </Col>
          </Row>
          <Card size="small" title="字段画像" className="glass-card">
            <Table
              size="small"
              rowKey="name"
              dataSource={cols}
              pagination={false}
              columns={[
                { title: "字段", dataIndex: "name" },
                {
                  title: "类型",
                  dataIndex: "type",
                  render: (t: string) => <Tag color={TYPE_COLOR[t]}>{t}</Tag>,
                },
                { title: "缺失", render: (_, r) => `${r.missing} (${(r.missing_rate * 100).toFixed(1)}%)` },
                { title: "去重值", dataIndex: "distinct" },
                {
                  title: "统计摘要",
                  render: (_, r) => {
                    const s = r.stats || {};
                    const top = (r.top || []).slice(0, 3).map((t: any) => `${t.value}×${t.count}`).join("，");
                    const stat = Object.entries(s).map(([k, v]) => `${k}=${v}`).join("，");
                    return [stat, top].filter(Boolean).join(" | ");
                  },
                },
              ]}
            />
          </Card>
        </>
      )}
    </div>
  );
}
