import { useState } from "react";
import { Layout, Menu } from "antd";
import AnalysisConsole from "./pages/AnalysisConsole";

const { Sider, Content } = Layout;

const PAGES = ["工作台", "分析任务", "数据集管理", "执行追踪", "证据中心", "评测中心"];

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
          {page === "分析任务" ? <AnalysisConsole /> : <div className="placeholder">{page} · 开发中</div>}
        </Content>
      </Layout>
    </Layout>
  );
}
