import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, Col, Drawer, Row, Statistic, Table } from "antd";
import { datasetProfile, listDatasets } from "../services/api";
import { localizeDatasetName, useI18n } from "../i18n";

export default function Datasets() {
  const { t } = useI18n();
  const datasets = useQuery({ queryKey: ["datasets"], queryFn: listDatasets });
  const [selected, setSelected] = useState<string | null>(null);
  const profile = useQuery({
    queryKey: ["profile", selected],
    queryFn: () => datasetProfile(selected!),
    enabled: !!selected,
  });

  const p = (profile.data || {}) as Record<string, any>;
  const qc = p.quality_counts || {};
  const metrics = p.metrics || {};

  return (
    <div>
      <Card size="small" title={t("datasets.title")} className="glass-card">
        <Table
          size="small"
          rowKey="key"
          dataSource={datasets.data?.datasets || []}
          onRow={(r) => ({ onClick: () => setSelected(r.key), style: { cursor: "pointer" } })}
          columns={[
            { title: t("datasets.name"), dataIndex: "name", render: (name: string) => localizeDatasetName(name, t) },
            { title: "orders", render: (_, r) => (r as any).files["orders.csv"] },
            { title: "order_items", render: (_, r) => (r as any).files["order_items.csv"] },
            { title: "refunds", render: (_, r) => (r as any).files["refunds.csv"] },
            { title: "products", render: (_, r) => (r as any).files["products.csv"] },
            { title: t("datasets.totalRows"), dataIndex: "total_rows" },
          ]}
          pagination={false}
        />
      </Card>
      <Drawer title={`${t("datasets.drawerTitle")} · ${selected || ""}`} open={!!selected} onClose={() => setSelected(null)} width={640}>
        <Row gutter={12}>
          {Object.entries(metrics as Record<string, number>).map(([k, v]) => (
            <Col span={12} key={k}>
              <Card size="small" className="glass-card" style={{ marginBottom: 8 }}>
                <Statistic title={k} value={v} />
              </Card>
            </Col>
          ))}
        </Row>
        <Card size="small" title={t("datasets.quality")} className="glass-card">
          {Object.entries(qc as Record<string, number>).map(([k, v]) => (
            <div key={k}>
              {k}：<b>{v}</b>
            </div>
          ))}
        </Card>
      </Drawer>
    </div>
  );
}
