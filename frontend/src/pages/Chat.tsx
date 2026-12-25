import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Button, Collapse, Input, Select, Spin, Switch, Table, Tag } from "antd";
import { chat, genericAnalyze, genericFiles, genericSamples, genericUpload } from "../services/api";

const { TextArea } = Input;

const SUGGESTIONS = [
  "本月净销售额是多少？环比变化如何？",
  "找出数据中的重复订单和金额单位问题",
  "按产品类别拆分销售额并给出结论",
  "哪些数据质量问题可能影响结论？",
];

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
  const msgsRef = useRef<HTMLDivElement>(null);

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

  useEffect(() => {
    const el = msgsRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, loading]);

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
        setMessages([...next, { role: "assistant", content: "分析已完成，结论报告见右侧面板。", decision: r.verdict?.decision }]);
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
  const passed = verdict.decision === "PASS";

  return (
    <div className="chat-shell">
      <section className="chat-main">
        <div className="chat-toolbar">
          <div className="mode-toggle">
            <span className="toolbar-label">数据模式</span>
            <Switch size="small" checked={dataMode} onChange={setDataMode} />
          </div>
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
          <div className="toolbar-spacer" />
          {dataMode && file && <span className="toolbar-label">当前文件：{file}</span>}
        </div>

        <div className="context-wrap">
          <Collapse
            size="small"
            ghost
            className="context-collapse"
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
        </div>

        <div className="chat-msgs" ref={msgsRef}>
          {messages.length === 0 && (
            <div className="chat-welcome">
              <div className="welcome-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
                  <path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z" />
                </svg>
              </div>
              <h2 className="welcome-title">开始一次可信分析</h2>
              <p className="welcome-desc">
                直接提问即可开始。开启数据模式后，可指定数据源与文件，系统会规划口径、执行计算，并由 Reviewer 独立复核后给出结论。
              </p>
              <div className="suggestions">
                {SUGGESTIONS.map((s) => (
                  <button key={s} className="suggestion" onClick={() => setInput(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`msg-row ${m.role}`}>
              <div className={`msg-avatar ${m.role === "assistant" ? "ai" : "user"}`}>{m.role === "assistant" ? "AI" : "我"}</div>
              <div className={`msg ${m.role}`}>
                {m.decision && (
                  <div className="msg-tag">
                    <Tag color={m.decision === "PASS" ? "green" : "purple"}>{m.decision}</Tag>
                  </div>
                )}
                {m.content}
              </div>
            </div>
          ))}
          {loading && (
            <div className="msg-row assistant">
              <div className="msg-avatar ai">AI</div>
              <div className="msg assistant" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Spin size="small" />
                分析中，请稍候…
              </div>
            </div>
          )}
        </div>

        <div className="chat-input">
          <div className="composer">
            <TextArea
              variant="borderless"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onPressEnter={(e) => {
                if (!e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              placeholder="输入你的问题，例如：本月净销售额是多少？"
              autoSize={{ minRows: 1, maxRows: 4 }}
            />
            <Button type="primary" loading={loading} onClick={send}>
              发送
            </Button>
          </div>
          <div className="composer-hint">Enter 发送 · Shift + Enter 换行</div>
        </div>
      </section>

      <aside className="chat-side">
        <div className="side-head">
          <span>结论报告</span>
          {verdict.decision && <Tag color={passed ? "green" : "purple"}>{verdict.decision}</Tag>}
        </div>
        {!result ? (
          <div className="side-empty">
            <div className="side-empty-icon">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10z" />
                <path d="m9 12 2 2 4-4" />
              </svg>
            </div>
            <div>
              分析结果会显示在这里
              <br />
              在左侧开启数据模式并提问，即可运行三智能体流水线
            </div>
          </div>
        ) : (
          <div className="side-body">
            {verdict.decision && (
              <div className={"verdict-banner " + (passed ? "pass" : "other")}>
                <span className="verdict-dot" />
                <strong>{verdict.decision}</strong>
                <span>{passed ? "Reviewer 已通过独立复核" : "Reviewer 未通过复核"}</span>
              </div>
            )}
            <div className="side-report">{verdict.report || outcome.conclusion_draft}</div>
            {results.length > 0 && (
              <div>
                <div className="side-section-title">计算结果</div>
                <Table
                  size="small"
                  rowKey={(_r, i) => String(i)}
                  dataSource={results}
                  pagination={{ pageSize: 6 }}
                  columns={Object.keys(results[0] || {}).map((k) => ({ title: k, dataIndex: k }))}
                />
              </div>
            )}
            <div>
              <div className="side-section-title">分析计划</div>
              <div className="side-plan">
                <div>分析类型：{plan.analysis_type}</div>
                {plan.group_by && <div>分组列：{plan.group_by}</div>}
                {plan.metric && <div>指标：{JSON.stringify(plan.metric)}</div>}
              </div>
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}
