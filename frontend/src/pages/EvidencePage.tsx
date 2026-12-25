import { Tabs } from "antd";
import Evidence from "./Evidence";
import Trace from "./Trace";

export default function EvidencePage() {
  return (
    <Tabs
      size="small"
      className="page-tabs"
      items={[
        { key: "evidence", label: "证据中心", children: <Evidence /> },
        { key: "trace", label: "执行追踪", children: <Trace /> },
      ]}
    />
  );
}
