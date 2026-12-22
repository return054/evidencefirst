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

const PAGES = ["工作台", "分析任务", "通用画像", "智能分析", "数据集管理", "执行追踪", "证据中心", "评测中心", "对话"];

export default function App() {
  const [page, setPage] = useState("分析任务");
  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider theme="dark" width={176}>
        <div className="brand">SalesProof</div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[page]}
          items={PAGES.map((p) => ({ key: p, label: p }))}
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
