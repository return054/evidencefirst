import { useState } from "react";
import { Layout } from "antd";
import Chat from "./pages/Chat";
import DataPage from "./pages/DataPage";
import EvidencePage from "./pages/EvidencePage";
import Evaluation from "./pages/Evaluation";

const TABS = [
  { key: "对话", label: "对话" },
  { key: "数据", label: "数据" },
  { key: "证据", label: "证据" },
  { key: "评测", label: "评测" },
];

export default function App() {
  const [page, setPage] = useState("对话");
  return (
    <Layout style={{ minHeight: "100vh", background: "#0b0f14" }}>
      <div className="topbar">
        <div className="brand">SalesProof</div>
        <nav className="nav">
          {TABS.map((t) => (
            <button
              key={t.key}
              className={"nav-item" + (page === t.key ? " active" : "")}
              onClick={() => setPage(t.key)}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </div>
      <Layout.Content style={{ padding: 16 }}>
        {page === "对话" && <Chat />}
        {page === "数据" && <DataPage />}
        {page === "证据" && <EvidencePage />}
        {page === "评测" && <Evaluation />}
      </Layout.Content>
    </Layout>
  );
}
