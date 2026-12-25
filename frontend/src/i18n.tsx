import { createContext, useContext, useState, type ReactNode } from "react";

export type Lang = "zh" | "en";

const DICT = {
  "brand.sub": { zh: "Evidence-first Analytics", en: "Evidence-first Analytics" },

  "nav.chat": { zh: "对话", en: "Chat" },
  "nav.data": { zh: "数据", en: "Data" },
  "nav.evidence": { zh: "证据", en: "Evidence" },
  "nav.eval": { zh: "评测", en: "Evaluation" },

  "page.chat.title": { zh: "分析对话", en: "Analysis Chat" },
  "page.chat.sub": {
    zh: "描述你的问题，Planner、Analyst、Reviewer 三个智能体协作计算并独立复核",
    en: "Describe your question; Planner, Analyst, and Reviewer collaborate to compute and independently verify",
  },
  "page.data.title": { zh: "数据工作台", en: "Data Workbench" },
  "page.data.sub": {
    zh: "管理数据集，查看字段画像、类型分布与质量问题",
    en: "Manage datasets and inspect column profiles, type distribution, and quality issues",
  },
  "page.evidence.title": { zh: "证据中心", en: "Evidence Center" },
  "page.evidence.sub": {
    zh: "复核每次运行的证据记录、文件哈希与完整执行轨迹",
    en: "Review evidence records, file hashes, and full execution traces for each run",
  },
  "page.eval.title": { zh: "评测", en: "Evaluation" },
  "page.eval.sub": {
    zh: "Reviewer 挑战案例集与最近一次评测结果",
    en: "Reviewer challenge cases and the latest evaluation results",
  },

  "pipeline.title": { zh: "协作流水线", en: "Collaboration Pipeline" },
  "pipeline.planner": { zh: "Planner · 规划口径", en: "Planner · Define rules" },
  "pipeline.analyst": { zh: "Analyst · 计算取证", en: "Analyst · Compute & evidence" },
  "pipeline.reviewer": { zh: "Reviewer · 独立复核", en: "Reviewer · Independent review" },
  "side.tagline": { zh: "每个数字都有证据链", en: "Every number has an evidence chain" },
  "head.pill": { zh: "本地工作台", en: "Local workspace" },

  "chat.dataMode": { zh: "数据模式", en: "Data mode" },
  "chat.samples": { zh: "内置样例", en: "Built-in samples" },
  "chat.uploaded": { zh: "上传数据", en: "Uploaded data" },
  "chat.selectFile": { zh: "选择文件", en: "Select file" },
  "chat.uploadCsv": { zh: "上传CSV", en: "Upload CSV" },
  "chat.currentFile": { zh: "当前文件：", en: "Current file: " },
  "chat.contextLabel": { zh: "数据背景与条件（可选）", en: "Data context & conditions (optional)" },
  "chat.contextPlaceholder": {
    zh: "这些数据是什么、字段含义、数据间关系、业务口径。写一次，后续对话和分析都会带上。",
    en: "What the data is, field meanings, relationships, and business rules. Write it once and it will be included in later chat and analysis.",
  },
  "chat.welcome.title": { zh: "开始一次可信分析", en: "Start a trustworthy analysis" },
  "chat.welcome.desc": {
    zh: "直接提问即可开始。开启数据模式后，可指定数据源与文件，系统会规划口径、执行计算，并由 Reviewer 独立复核后给出结论。",
    en: "Just ask a question to begin. Turn on Data mode to pick a source and file; the system plans the metric rules, computes results, and lets the Reviewer independently verify them.",
  },
  "chat.suggest1": { zh: "本月净销售额是多少？环比变化如何？", en: "What was this month's net sales and month-over-month growth?" },
  "chat.suggest2": { zh: "找出数据中的重复订单和金额单位问题", en: "Find duplicate orders and amount-unit issues in the data" },
  "chat.suggest3": { zh: "按产品类别拆分销售额并给出结论", en: "Break down sales by product category and summarize" },
  "chat.suggest4": { zh: "哪些数据质量问题可能影响结论？", en: "Which data quality issues could affect the conclusion?" },
  "chat.thinking": { zh: "分析中，请稍候…", en: "Analyzing, please wait…" },
  "chat.inputPlaceholder": {
    zh: "输入你的问题，例如：本月净销售额是多少？",
    en: "Ask a question, e.g. What was this month's net sales?",
  },
  "chat.send": { zh: "发送", en: "Send" },
  "chat.hint": { zh: "Enter 发送 · Shift + Enter 换行", en: "Enter to send · Shift + Enter for a new line" },
  "chat.reportTitle": { zh: "结论报告", en: "Conclusion Report" },
  "chat.sideEmpty1": { zh: "分析结果会显示在这里", en: "Analysis results will appear here" },
  "chat.sideEmpty2": {
    zh: "在左侧开启数据模式并提问，即可运行三智能体流水线",
    en: "Turn on Data mode on the left and ask a question to run the three-agent pipeline",
  },
  "chat.done": {
    zh: "分析已完成，结论报告见右侧面板。",
    en: "Analysis complete. See the conclusion report on the right.",
  },
  "chat.uploadFailed": { zh: "上传失败：", en: "Upload failed: " },
  "chat.error": { zh: "出错：", en: "Error: " },
  "chat.verdictPass": { zh: "Reviewer 已通过独立复核", en: "Reviewer passed independent verification" },
  "chat.verdictOther": { zh: "Reviewer 未通过复核", en: "Reviewer did not pass verification" },
  "chat.results": { zh: "计算结果", en: "Results" },
  "chat.plan": { zh: "分析计划", en: "Analysis Plan" },
  "chat.planType": { zh: "分析类型：", en: "Analysis type: " },
  "chat.planGroup": { zh: "分组列：", en: "Group by: " },
  "chat.planMetric": { zh: "指标：", en: "Metric: " },
  "chat.me": { zh: "我", en: "Me" },

  "data.tab.datasets": { zh: "数据集管理", en: "Datasets" },
  "data.tab.profile": { zh: "通用画像", en: "Generic Profiler" },
  "datasets.title": { zh: "数据集管理", en: "Datasets" },
  "datasets.name": { zh: "名称", en: "Name" },
  "datasets.totalRows": { zh: "总行数", en: "Total rows" },
  "datasets.small": { zh: "小案例", en: "Small case" },
  "datasets.large": { zh: "大案例", en: "Large case" },
  "datasets.uploadedPrefix": { zh: "上传数据 ", en: "Uploaded data " },
  "datasets.drawerTitle": { zh: "数据画像", en: "Data Profile" },
  "datasets.quality": { zh: "质量问题", en: "Quality Issues" },

  "profiler.samples": { zh: "内置样例", en: "Built-in samples" },
  "profiler.selectFile": { zh: "选择文件", en: "Select file" },
  "profiler.upload": { zh: "上传任意 CSV", en: "Upload any CSV" },
  "profiler.uploaded": { zh: "上传数据", en: "Uploaded data" },
  "profiler.empty": { zh: "选择或上传一个 CSV 文件", en: "Select or upload a CSV file" },
  "profiler.rows": { zh: "总行数", en: "Total rows" },
  "profiler.cols": { zh: "字段数", en: "Columns" },
  "profiler.dupRows": { zh: "重复行", en: "Duplicate rows" },
  "profiler.typeDist": { zh: "列类型分布", en: "Column Type Distribution" },
  "profiler.fingerprint": { zh: "文件指纹", en: "File Fingerprint" },
  "profiler.columnProfile": { zh: "字段画像", en: "Column Profiles" },
  "profiler.colName": { zh: "字段", en: "Column" },
  "profiler.colType": { zh: "类型", en: "Type" },
  "profiler.colMissing": { zh: "缺失", en: "Missing" },
  "profiler.colDistinct": { zh: "去重值", en: "Distinct" },
  "profiler.colStats": { zh: "统计摘要", en: "Summary" },
  "profiler.uploadSuccess": { zh: "已上传", en: "Uploaded" },
  "profiler.filesUnit": { zh: "个文件", en: "file(s)" },
  "profiler.uploadFailed": { zh: "上传失败：", en: "Upload failed: " },

  "ev.tab.evidence": { zh: "证据中心", en: "Evidence" },
  "ev.tab.trace": { zh: "执行追踪", en: "Execution Trace" },
  "ev.title": { zh: "证据中心", en: "Evidence Center" },
  "ev.traceTitle": { zh: "执行追踪", en: "Execution Trace" },
  "ev.selectRun": { zh: "选择运行记录", en: "Select a run" },
  "ev.pickEvidence": { zh: "选择一次运行记录查看证据", en: "Select a run to view evidence" },
  "ev.pickTrace": { zh: "选择一次运行记录查看追踪", en: "Select a run to view its trace" },

  "eval.caseCount": { zh: "Reviewer 挑战案例总数", en: "Reviewer challenge cases" },
  "eval.resultFiles": { zh: "评测结果文件", en: "Evaluation result files" },
  "eval.recent": { zh: "最近评测结果", en: "Recent Evaluation Results" },
  "eval.empty": { zh: "还没有评测结果文件", en: "No evaluation result files yet" },
  "eval.resultItem": { zh: "结果", en: "Result" },
} as const;

export type I18nKey = keyof typeof DICT;

interface I18nValue {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: I18nKey) => string;
}

const I18nContext = createContext<I18nValue>({
  lang: "zh",
  setLang: () => {},
  t: (key) => DICT[key].zh,
});

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    const saved = typeof localStorage !== "undefined" ? localStorage.getItem("ef-lang") : null;
    return saved === "en" ? "en" : "zh";
  });

  const setLang = (next: Lang) => {
    setLangState(next);
    try {
      localStorage.setItem("ef-lang", next);
    } catch {
      // ignore storage failures
    }
  };

  const t = (key: I18nKey) => DICT[key][lang];

  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  return useContext(I18nContext);
}

export function localizeDatasetName(name: string, t: (key: I18nKey) => string) {
  if (name === "小案例") return t("datasets.small");
  if (name === "大案例") return t("datasets.large");
  if (name.startsWith("上传数据 ")) return t("datasets.uploadedPrefix") + name.slice(5);
  return name;
}
