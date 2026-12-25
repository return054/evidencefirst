import { Tabs } from "antd";
import Datasets from "./Datasets";
import GenericProfiler from "./GenericProfiler";
import { useI18n } from "../i18n";

export default function DataPage() {
  const { t } = useI18n();
  return (
    <Tabs
      size="small"
      className="page-tabs"
      items={[
        { key: "datasets", label: t("data.tab.datasets"), children: <Datasets /> },
        { key: "profile", label: t("data.tab.profile"), children: <GenericProfiler /> },
      ]}
    />
  );
}
