import { useState } from "react";
import { Button, Card, Input, Space, Spin } from "antd";
import { chat } from "../services/api";

const { TextArea } = Input;

interface Msg {
  role: "user" | "assistant";
  content: string;
}

export default function Chat() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [context, setContext] = useState("");
  const [loading, setLoading] = useState(false);

  async function send() {
    const text = input.trim();
    if (!text || loading) return;
    const next: Msg[] = [...messages, { role: "user", content: text }];
    setMessages(next);
    setInput("");
    setLoading(true);
    try {
      const reply = await chat(next, context);
      setMessages([...next, { role: "assistant", content: reply }]);
    } catch (err) {
      setMessages([...next, { role: "assistant", content: `出错：${String(err)}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card size="small" title="对话" style={{ maxWidth: 760, margin: "0 auto" }}>
      <TextArea
        value={context}
        onChange={(e) => setContext(e.target.value)}
        placeholder="可选：先告诉它这些数据是什么、字段含义、数据间关系、业务口径等。写一次，后续对话都会带上。"
        autoSize={{ minRows: 2, maxRows: 5 }}
        style={{ marginBottom: 12 }}
      />
      <div style={{ minHeight: 360, maxHeight: 480, overflow: "auto", display: "flex", flexDirection: "column", gap: 10 }}>
        {messages.map((m, i) => (
          <div
            key={i}
            style={{
              alignSelf: m.role === "user" ? "flex-end" : "flex-start",
              background: m.role === "user" ? "#123c5c" : "#0d1524",
              padding: "8px 12px",
              borderRadius: 8,
              maxWidth: "80%",
              whiteSpace: "pre-wrap",
            }}
          >
            {m.content}
          </div>
        ))}
        {loading && <Spin />}
      </div>
      <Space.Compact style={{ width: "100%", marginTop: 12 }}>
        <Input value={input} onChange={(e) => setInput(e.target.value)} onPressEnter={send} placeholder="输入问题，回车发送" />
        <Button type="primary" onClick={send}>发送</Button>
      </Space.Compact>
    </Card>
  );
}
