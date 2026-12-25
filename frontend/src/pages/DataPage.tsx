import { Tabs } from "antd";
import Datasets from "./Datasets";
import GenericProfiler from "./GenericProfiler";

export default function DataPage() {
  return (
    <Tabs
      size="small"
      className="page-tabs"
      items={[
        { key: "datasets", label: "数据集管理", children: <Datasets /> },
        { key: "profile", label: "通用画像", children: <GenericProfiler /> },
      ]}
    />
  );
}
