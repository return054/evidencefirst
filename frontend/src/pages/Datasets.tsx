import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, Col, Drawer, Row, Statistic, Table } from "antd";
import { datasetProfile, listDatasets } from "../services/api";

export default function Datasets() {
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
      <Card size="small" title="数据集管理" className="glass-card">
        <Table
          size="small"
          rowKey="key"
          dataSource={datasets.data?.datasets || []}
          onRow={(r) => ({ onClick: () => setSelected(r.key), style: { cursor: "pointer" } })}
          columns={[
            { title: "名称", dataIndex: "name" },
            { title: "orders", render: (_, r) => (r as any).files["orders.csv"] },
            { title: "order_items", render: (_, r) => (r as any).files["order_items.csv"] },
            { title: "refunds", render: (_, r) => (r as any).files["refunds.csv"] },
            { title: "products", render: (_, r) => (r as any).files["products.csv"] },
            { title: "总行数", dataIndex: "total_rows" },
          ]}
          pagination={false}
        />
      </Card>
      <Drawer title={`数据画像 · ${selected || ""}`} open={!!selected} onClose={() => setSelected(null)} width={640}>
        <Row gutter={12}>
          {Object.entries(metrics as Record<string, number>).map(([k, v]) => (
            <Col span={12} key={k}>
              <Card size="small" className="glass-card" style={{ marginBottom: 8 }}>
                <Statistic title={k} value={v} />
              </Card>
            </Col>
          ))}
        </Row>
        <Card size="small" title="质量问题" className="glass-card">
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
