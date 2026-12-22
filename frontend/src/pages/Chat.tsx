import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button, Collapse, Input, Select, Space, Spin, Switch, Table, Tag } from "antd";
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
  const [result, setResult] = useState<Record<string, any> | null>(null);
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
        setResult(null);
        const r = await genericAnalyze(gid, file, text, context);
        setResult(r);
        setMessages([...next, { role: "assistant", content: "分析已完成，结果见右侧面板。", decision: r.verdict?.decision }]);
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

  const plan = (result?.plan || {}) as Record<string, any>;
  const outcome = (result?.outcome || {}) as Record<string, any>;
  const verdict = (result?.verdict || {}) as Record<string, any>;
  const results = (outcome.results || []) as Array<Record<string, any>>;

  return (
    <div className="chat-shell">
      <section className="chat-main">
        <div className="chat-toolbar">
          <Space size={6}>
            <span className="toolbar-label">数据模式</span>
            <Switch size="small" checked={dataMode} onChange={setDataMode} />
          </Space>
          {dataMode && (
            <>
              <Select
                size="small"
                style={{ width: 150 }}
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
        </div>

        <Collapse
          size="small"
          ghost
          items={[{
            key: "ctx",
            label: "数据背景与条件（可选）",
            children: (
              <TextArea
                value={context}
                onChange={(e) => setContext(e.target.value)}
                placeholder="这些数据是什么、字段含义、数据间关系、业务口径。写一次，后续对话和分析都会带上。"
                autoSize={{ minRows: 2, maxRows: 5 }}
              />
            ),
          }]}
        />

        <div className="chat-msgs">
          {messages.length === 0 && (
            <div className="chat-empty">
              告诉我你的问题，或者先填写数据背景
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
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

        <div className="chat-input">
          <Space.Compact style={{ width: "100%" }}>
            <Input value={input} onChange={(e) => setInput(e.target.value)} onPressEnter={send} placeholder="输入问题，回车发送" />
            <Button type="primary" loading={loading} onClick={send}>发送</Button>
          </Space.Compact>
        </div>
      </section>

      <aside className="chat-side">
        {!result ? (
          <div className="chat-empty">分析结果会显示在这里</div>
        ) : (
          <>
            <div className="side-head">
              <span>分析结果</span>
              {verdict.decision && <Tag color={verdict.decision === "PASS" ? "green" : "purple"}>{verdict.decision}</Tag>}
            </div>
            <div className="side-report">{verdict.report || outcome.conclusion_draft}</div>
            {results.length > 0 && (
              <Table
                size="small"
                rowKey={(_r, i) => String(i)}
                dataSource={results}
                pagination={{ pageSize: 6 }}
                columns={Object.keys(results[0] || {}).map((k) => ({ title: k, dataIndex: k }))}
              />
            )}
            <div className="side-plan">
              <div>分析类型：{plan.analysis_type}</div>
              {plan.group_by && <div>分组列：{plan.group_by}</div>}
              {plan.metric && <div>指标：{JSON.stringify(plan.metric)}</div>}
            </div>
          </>
        )}
      </aside>
    </div>
  );
}
