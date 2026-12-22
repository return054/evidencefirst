import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button, Card, Input, Select, Space, Spin, Switch, Tag } from "antd";
import { chat, genericAnalyze, genericFiles, genericSamples, genericUpload } from "../services/api";

const { TextArea } = Input;

interface Msg {
  role: "user" | "assistant";
  content: string;
  decision?: string;
}

export default function Chat() {
  const samples = useQuery({ queryKey: ["generic-samples"], queryFn: genericSamples });
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [context, setContext] = useState("");
  const [loading, setLoading] = useState(false);
  const [dataMode, setDataMode] = useState(false);
  const [gid, setGid] = useState("samples");
  const [files, setFiles] = useState<string[]>([]);
  const [file, setFile] = useState<string | undefined>();
  const [uploaded, setUploaded] = useState<Array<{ id: string; label: string }>>([]);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (gid === "samples") {
      setFiles(samples.data?.samples || []);
      setFile((f) => f || samples.data?.samples?.[0]);
    } else {
      genericFiles(gid).then((d) => {
        setFiles(d.files);
        setFile(d.files[0]);
      });
    }
  }, [gid, samples.data]);

  async function onUpload(list: FileList | null) {
    if (!list || !list.length) return;
    const payload: Record<string, string> = {};
    for (const f of Array.from(list)) payload[f.name] = await f.text();
    try {
      const data = await genericUpload(payload);
      setUploaded((prev) => [...prev.filter((u) => u.id !== data.id), { id: data.id, label: `上传数据 ${data.id.slice(0, 6)}` }]);
      setGid(data.id);
      setFiles(data.files);
      setFile(data.files[0]);
    } catch (err) {
      setMessages((prev) => [...prev, { role: "assistant", content: `上传失败：${String(err)}` }]);
    }
  }

  async function send() {
    const text = input.trim();
    if (!text || loading) return;
    const next: Msg[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setInput("");
    setLoading(true);
    try {
      if (dataMode && file) {
        const r = await genericAnalyze(gid, file, text, context);
        const report = (r.verdict?.report || r.outcome?.conclusion_draft || "未生成报告").toString();
        setMessages([...next, { role: "assistant", content: report, decision: r.verdict?.decision }]);
      } else {
        const reply = await chat(next, context);
        setMessages([...next, { role: "assistant", content: reply }]);
      }
    } catch (err) {
      setMessages([...next, { role: "assistant", content: `出错：${String(err)}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card
      size="small"
      title="对话"
      style={{ maxWidth: 860, margin: "0 auto", height: "calc(100vh - 48px)", display: "flex", flexDirection: "column" }}
      styles={{ body: { flex: 1, display: "flex", flexDirection: "column", minHeight: 0 } }}
    >
      <Space wrap style={{ marginBottom: 10 }}>
        <Space size={4}>
          <span style={{ color: "#8fa5c8", fontSize: 12 }}>带数据分析</span>
          <Switch size="small" checked={dataMode} onChange={setDataMode} />
        </Space>
        {dataMode && (
          <>
            <Select
              size="small"
              style={{ width: 160 }}
              value={gid}
              onChange={(v) => { setGid(v); setFile(undefined); }}
              options={[{ label: "内置样例", value: "samples" }, ...uploaded.map((u) => ({ label: u.label, value: u.id }))]}
            />
            <Select
              size="small"
              style={{ width: 220 }}
              placeholder="选择文件"
              value={file}
              onChange={setFile}
              options={files.map((f) => ({ label: f, value: f }))}
            />
            <input ref={fileRef} type="file" multiple accept=".csv" style={{ display: "none" }} onChange={(e) => onUpload(e.target.files)} />
            <Button size="small" onClick={() => fileRef.current?.click()}>上传CSV</Button>
          </>
        )}
      </Space>

      <TextArea
        value={context}
        onChange={(e) => setContext(e.target.value)}
        placeholder="先交代数据背景与条件：这些数据是什么、字段含义、数据间关系、业务口径。写一次，后续都会带上。"
        autoSize={{ minRows: 2, maxRows: 5 }}
        style={{ marginBottom: 10 }}
      />

      <div style={{ flex: 1, overflow: "auto", display: "flex", flexDirection: "column", gap: 10, minHeight: 0 }}>
        {messages.length === 0 && (
          <div style={{ color: "#6d7f9f", textAlign: "center", marginTop: 40 }}>
            在下面输入你的问题，或先填写上方的数据背景
          </div>
        )}
        {messages.map((m, i) => (
          <div
            key={i}
            style={{
              alignSelf: m.role === "user" ? "flex-end" : "flex-start",
              maxWidth: "86%",
              background: m.role === "user" ? "#123c5c" : "#0d1524",
              border: "1px solid #1b2940",
              padding: "10px 12px",
              borderRadius: 8,
              whiteSpace: "pre-wrap",
              lineHeight: 1.6,
            }}
          >
            {m.decision && (
              <div style={{ marginBottom: 6 }}>
                <Tag color={m.decision === "PASS" ? "green" : "purple"}>{m.decision}</Tag>
              </div>
            )}
            {m.content}
          </div>
        ))}
        {loading && <Spin style={{ alignSelf: "flex-start" }} />}
      </div>

      <Space.Compact style={{ width: "100%", marginTop: 10 }}>
        <Input value={input} onChange={(e) => setInput(e.target.value)} onPressEnter={send} placeholder="输入问题，回车发送" />
        <Button type="primary" onClick={send} loading={loading}>发送</Button>
      </Space.Compact>
    </Card>
  );
}
