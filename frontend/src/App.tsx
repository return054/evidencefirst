import { useState, type ReactNode } from "react";
import Chat from "./pages/Chat";
import DataPage from "./pages/DataPage";
import EvidencePage from "./pages/EvidencePage";
import Evaluation from "./pages/Evaluation";

interface Tab {
  key: string;
  label: string;
  title: string;
  sub: string;
  icon: ReactNode;
}

const icon = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);

const TABS: Tab[] = [
  {
    key: "对话",
    label: "对话",
    title: "分析对话",
    sub: "描述你的问题，Planner、Analyst、Reviewer 三个智能体协作计算并独立复核",
    icon: icon(<path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z" />),
  },
  {
    key: "数据",
    label: "数据",
    title: "数据工作台",
    sub: "管理数据集，查看字段画像、类型分布与质量问题",
    icon: icon(
      <>
        <ellipse cx="12" cy="5" rx="8" ry="3" />
        <path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5" />
        <path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" />
      </>,
    ),
  },
  {
    key: "证据",
    label: "证据",
    title: "证据中心",
    sub: "复核每次运行的证据记录、文件哈希与完整执行轨迹",
    icon: icon(
      <>
        <path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10z" />
        <path d="m9 12 2 2 4-4" />
      </>,
    ),
  },
  {
    key: "评测",
    label: "评测",
    title: "评测",
    sub: "Reviewer 挑战案例集与最近一次评测结果",
    icon: icon(
      <>
        <path d="M4 20V10" />
        <path d="M10 20V4" />
        <path d="M16 20v-7" />
        <path d="M22 20H2" />
      </>,
    ),
  },
];

const BRAND_ICON = icon(
  <>
    <path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10z" />
    <path d="m9 12 2 2 4-4" />
  </>,
);

export default function App() {
  const [page, setPage] = useState("对话");
  const current = TABS.find((t) => t.key === page) || TABS[0];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-logo">{BRAND_ICON}</div>
          <div className="brand-text">
            <div className="brand-name">EvidenceFirst</div>
            <div className="brand-sub">Evidence-first Analytics</div>
          </div>
        </div>

        <nav className="side-nav">
          {TABS.map((t) => (
            <button
              key={t.key}
              className={"side-nav-item" + (page === t.key ? " active" : "")}
              onClick={() => setPage(t.key)}
              title={t.label}
            >
              {t.icon}
              <span>{t.label}</span>
            </button>
          ))}
        </nav>

        <div className="side-foot">
          <div className="pipeline-card">
            <strong>协作流水线</strong>
            <div className="pipeline-flow">
              <span><i className="pipeline-dot" />Planner · 规划口径</span>
              <span><i className="pipeline-dot" />Analyst · 计算取证</span>
              <span><i className="pipeline-dot" />Reviewer · 独立复核</span>
            </div>
          </div>
          <div className="side-foot-text">每个数字都有证据链</div>
        </div>
      </aside>

      <main className="main-area">
        <header className="page-head">
          <div>
            <h1 className="page-title">{current.title}</h1>
            <div className="page-sub">{current.sub}</div>
          </div>
          <div className="head-pill">
            <span className="head-dot" />
            本地工作台
          </div>
        </header>
        <div className={"page-body" + (page === "对话" ? " chat-body" : "")}>
          {page === "对话" && <Chat />}
          {page === "数据" && <DataPage />}
          {page === "证据" && <EvidencePage />}
          {page === "评测" && <Evaluation />}
        </div>
      </main>
    </div>
  );
}
