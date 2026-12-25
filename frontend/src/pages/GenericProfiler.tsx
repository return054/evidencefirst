import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button, Card, Col, Descriptions, Empty, Row, Select, Statistic, Table, Tag, message } from "antd";
import * as echarts from "echarts";
import { genericFiles, genericProfile, genericSamples, genericUpload } from "../services/api";
import { useI18n } from "../i18n";

const TYPE_COLOR: Record<string, string> = {
  numeric: "#38bdf8",
  date: "#a78bfa",
  id: "#22d3ee",
  categorical: "#34d399",
  text: "#fbbf24",
  empty: "#6d7f9f",
};

export default function GenericProfiler() {
  const { t } = useI18n();
  const samples = useQuery({ queryKey: ["generic-samples"], queryFn: genericSamples });
  const [sourceId, setSourceId] = useState<string>("samples");
  const [files, setFiles] = useState<string[]>([]);
  const [file, setFile] = useState<string | undefined>();
  const [uploaded, setUploaded] = useState<Array<{ id: string }>>([]);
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
      setUploaded((prev) => [...prev.filter((u) => u.id !== data.id), { id: data.id }]);
      setSourceId(data.id);
      setFiles(data.files);
      setFile(data.files[0]);
      messageApi.success(`${t("profiler.uploadSuccess")} ${data.files.length} ${t("profiler.filesUnit")}`);
    } catch (err) {
      messageApi.error(`${t("profiler.uploadFailed")}${String(err)}`);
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
              options={[
                { label: t("profiler.samples"), value: "samples" },
                ...uploaded.map((u) => ({ label: `${t("profiler.uploaded")} ${u.id.slice(0, 6)}`, value: u.id })),
              ]}
            />
          </Col>
          <Col>
            <Select
              style={{ width: 280 }}
              placeholder={t("profiler.selectFile")}
              value={file}
              onChange={setFile}
              options={files.map((f) => ({ label: f, value: f }))}
            />
          </Col>
          <Col>
            <input ref={fileRef} type="file" multiple accept=".csv" style={{ display: "none" }} onChange={(e) => onUpload(e.target.files)} />
            <Button onClick={() => fileRef.current?.click()}>{t("profiler.upload")}</Button>
          </Col>
        </Row>
      </Card>

      {!file ? (
        <Card size="small" className="glass-card"><Empty description={t("profiler.empty")} /></Card>
      ) : (
        <>
          <Row gutter={12}>
            {[
              [t("profiler.rows"), p.rows],
              [t("profiler.cols"), (p.columns || []).length],
              [t("profiler.dupRows"), p.duplicate_rows],
            ].map(([label, value]) => (
              <Col span={8} key={String(label)}>
                <Card size="small" className="glass-card"><Statistic title={label} value={Number(value || 0)} /></Card>
              </Col>
            ))}
          </Row>
          <Row gutter={12}>
            <Col span={12}>
              <Card size="small" title={t("profiler.typeDist")} className="glass-card">
                <div ref={typeChartRef} style={{ height: 240 }} />
              </Card>
            </Col>
            <Col span={12}>
              <Card size="small" title={t("profiler.fingerprint")} className="glass-card">
                <Descriptions size="small" column={1}>
                  <Descriptions.Item label="SHA-256">{(p.sha256 || "").slice(0, 24)}…</Descriptions.Item>
                </Descriptions>
              </Card>
            </Col>
          </Row>
          <Card size="small" title={t("profiler.columnProfile")} className="glass-card">
            <Table
              size="small"
              rowKey="name"
              dataSource={cols}
              pagination={false}
              columns={[
                { title: t("profiler.colName"), dataIndex: "name" },
                {
                  title: t("profiler.colType"),
                  dataIndex: "type",
                  render: (type: string) => <Tag color={TYPE_COLOR[type]}>{type}</Tag>,
                },
                { title: t("profiler.colMissing"), render: (_, r) => `${r.missing} (${(r.missing_rate * 100).toFixed(1)}%)` },
                { title: t("profiler.colDistinct"), dataIndex: "distinct" },
                {
                  title: t("profiler.colStats"),
                  render: (_, r) => {
                    const s = r.stats || {};
                    const top = (r.top || []).slice(0, 3).map((item: any) => `${item.value}×${item.count}`).join("，");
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
