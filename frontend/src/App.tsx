import { useState } from "react";
import { Layout, Menu } from "antd";
import AnalysisConsole from "./pages/AnalysisConsole";
import Dashboard from "./pages/Dashboard";
import Datasets from "./pages/Datasets";
import Trace from "./pages/Trace";
import Evidence from "./pages/Evidence";
import Evaluation from "./pages/Evaluation";
import GenericProfiler from "./pages/GenericProfiler";
import GenericAnalysis from "./pages/GenericAnalysis";
import Chat from "./pages/Chat";

const { Sider, Content } = Layout;

const MENU: Array<{ type: "group"; label: string; children: Array<{ key: string; label: string }> }> = [
  {
    type: "group",
    label: "对话",
    children: [
      { key: "对话", label: "对话" },
      { key: "工作台", label: "工作台" },
    ],
  },
  {
    type: "group",
    label: "分析",
    children: [
      { key: "分析任务", label: "分析任务" },
      { key: "智能分析", label: "智能分析" },
      { key: "通用画像", label: "通用画像" },
    ],
  },
  {
    type: "group",
    label: "数据与证据",
    children: [
      { key: "数据集管理", label: "数据集管理" },
      { key: "证据中心", label: "证据中心" },
      { key: "执行追踪", label: "执行追踪" },
    ],
  },
  {
    type: "group",
    label: "评测",
    children: [{ key: "评测中心", label: "评测中心" }],
  },
];

export default function App() {
  const [page, setPage] = useState("对话");
  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider theme="dark" width={176}>
        <div className="brand">SalesProof</div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[page]}
          items={MENU}
          onClick={(e) => setPage(e.key)}
        />
      </Sider>
      <Layout>
        <Content style={{ padding: 16 }}>
          {page === "分析任务" && <AnalysisConsole />}
          {page === "工作台" && <Dashboard />}
          {page === "数据集管理" && <Datasets />}
          {page === "通用画像" && <GenericProfiler />}
          {page === "智能分析" && <GenericAnalysis />}
          {page === "执行追踪" && <Trace />}
          {page === "证据中心" && <Evidence />}
          {page === "评测中心" && <Evaluation />}
          {page === "对话" && <Chat />}
        </Content>
      </Layout>
    </Layout>
  );
}
