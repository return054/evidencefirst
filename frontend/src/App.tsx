import { lazy, Suspense, useState, type ReactNode } from "react";
import Chat from "./pages/Chat";

const DataPage = lazy(() => import("./pages/DataPage"));
const EvidencePage = lazy(() => import("./pages/EvidencePage"));
const Evaluation = lazy(() => import("./pages/Evaluation"));
import { useI18n, type I18nKey } from "./i18n";

interface Tab {
  key: string;
  label: I18nKey;
  title: I18nKey;
  sub: I18nKey;
  icon: ReactNode;
}

const icon = (children: ReactNode) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);

const TABS: Tab[] = [
  {
    key: "chat",
    label: "nav.chat",
    title: "page.chat.title",
    sub: "page.chat.sub",
    icon: icon(<path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z" />),
  },
  {
    key: "data",
    label: "nav.data",
    title: "page.data.title",
    sub: "page.data.sub",
    icon: icon(
      <>
        <ellipse cx="12" cy="5" rx="8" ry="3" />
        <path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5" />
        <path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" />
      </>,
    ),
  },
  {
    key: "evidence",
    label: "nav.evidence",
    title: "page.evidence.title",
    sub: "page.evidence.sub",
    icon: icon(
      <>
        <path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10z" />
        <path d="m9 12 2 2 4-4" />
      </>,
    ),
  },
  {
    key: "eval",
    label: "nav.eval",
    title: "page.eval.title",
    sub: "page.eval.sub",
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
  const [page, setPage] = useState("chat");
  const { lang, setLang, t } = useI18n();
  const current = TABS.find((item) => item.key === page) || TABS[0];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-logo">{BRAND_ICON}</div>
          <div className="brand-text">
            <div className="brand-name">EvidenceFirst</div>
            <div className="brand-sub">{t("brand.sub")}</div>
          </div>
        </div>

        <nav className="side-nav">
          {TABS.map((item) => (
            <button
              key={item.key}
              className={"side-nav-item" + (page === item.key ? " active" : "")}
              onClick={() => setPage(item.key)}
              title={t(item.label)}
            >
              {item.icon}
              <span>{t(item.label)}</span>
            </button>
          ))}
        </nav>

        <div className="side-foot">
          <div className="lang-toggle">
            <button className={lang === "zh" ? "active" : ""} onClick={() => setLang("zh")}>中文</button>
            <button className={lang === "en" ? "active" : ""} onClick={() => setLang("en")}>EN</button>
          </div>
          <div className="pipeline-card">
            <strong>{t("pipeline.title")}</strong>
            <div className="pipeline-flow">
              <span><i className="pipeline-dot" />{t("pipeline.planner")}</span>
              <span><i className="pipeline-dot" />{t("pipeline.analyst")}</span>
              <span><i className="pipeline-dot" />{t("pipeline.reviewer")}</span>
            </div>
          </div>
          <div className="side-foot-text">{t("side.tagline")}</div>
        </div>
      </aside>

      <main className="main-area">
        <header className="page-head">
          <div>
            <h1 className="page-title">{t(current.title)}</h1>
            <div className="page-sub">{t(current.sub)}</div>
          </div>
          <div className="head-pill">
            <span className="head-dot" />
            {t("head.pill")}
          </div>
        </header>
        <div className={"page-body" + (page === "chat" ? " chat-body" : "")}>
          <Suspense fallback={<div className="page-loading">Loading…</div>}>
            {page === "chat" && <Chat />}
            {page === "data" && <DataPage />}
            {page === "evidence" && <EvidencePage />}
            {page === "eval" && <Evaluation />}
          </Suspense>
        </div>
      </main>
    </div>
  );
}
