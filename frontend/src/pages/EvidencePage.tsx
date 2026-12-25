import { Tabs } from "antd";
import Evidence from "./Evidence";
import Trace from "./Trace";
import { useI18n } from "../i18n";

export default function EvidencePage() {
  const { t } = useI18n();
  return (
    <Tabs
      size="small"
      className="page-tabs"
      items={[
        { key: "evidence", label: t("ev.tab.evidence"), children: <Evidence /> },
        { key: "trace", label: t("ev.tab.trace"), children: <Trace /> },
      ]}
    />
  );
}
