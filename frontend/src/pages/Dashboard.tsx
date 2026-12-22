import { useQuery } from "@tanstack/react-query";
import { Card, Col, Row, Statistic, Table, Tag } from "antd";
import { evalsSummary, listDatasets, listRuns } from "../services/api";

export default function Dashboard() {
  const datasets = useQuery({ queryKey: ["datasets"], queryFn: listDatasets });
  const runs = useQuery({ queryKey: ["runs"], queryFn: listRuns });
  const evals = useQuery({ queryKey: ["evals"], queryFn: evalsSummary });

  const totalRows = (datasets.data?.datasets || []).reduce((s, d) => s + d.total_rows, 0);
  const caseCount = Number((evals.data as Record<string, unknown>)?.case_count || 0);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      <Row gutter={12}>
        {[
          ["数据集", datasets.data?.datasets.length || 0],
          ["数据记录", totalRows],
          ["运行记录", runs.data?.runs.length || 0],
          ["评测案例", caseCount],
        ].map(([label, value]) => (
          <Col span={6} key={String(label)}>
            <Card size="small">
              <Statistic title={label} value={Number(value)} />
            </Card>
          </Col>
        ))}
      </Row>
      <Card size="small" title="最近运行">
        <Table
          size="small"
          rowKey="file"
          dataSource={runs.data?.runs || []}
          columns={[
            { title: "记录", dataIndex: "file" },
            { title: "标签", dataIndex: "label" },
            {
              title: "裁决",
              dataIndex: "decision",
              render: (d?: string) =>
                d ? (
                  <Tag color={d === "PASS" ? "green" : d === "REJECT" ? "red" : d === "BLOCKED" ? "purple" : "blue"}>{d}</Tag>
                ) : (
                  "—"
                ),
            },
          ]}
          pagination={{ pageSize: 8 }}
        />
      </Card>
    </div>
  );
}
