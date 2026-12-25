import { useQuery } from "@tanstack/react-query";
import { Card, Col, Collapse, Empty, Row, Statistic } from "antd";
import { evalsSummary } from "../services/api";

export default function Evaluation() {
  const evals = useQuery({ queryKey: ["evals"], queryFn: evalsSummary });
  const data = (evals.data || {}) as Record<string, any>;
  const results = (data.result_files || []) as Array<Record<string, any>>;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <Row gutter={16}>
        <Col span={12}>
          <Card size="small" className="glass-card">
            <Statistic title="Reviewer 挑战案例总数" value={Number(data.case_count || 0)} />
          </Card>
        </Col>
        <Col span={12}>
          <Card size="small" className="glass-card">
            <Statistic title="评测结果文件" value={results.length} />
          </Card>
        </Col>
      </Row>
      <Card size="small" className="glass-card" title="最近评测结果">
        {results.length ? (
          <Collapse
            size="small"
            items={results.map((r, i) => ({
              key: String(i),
              label: (r.file as string) || `结果 ${i + 1}`,
              children: <pre className="json">{JSON.stringify(r, null, 2)}</pre>,
            }))}
          />
        ) : (
          <Empty description="还没有评测结果文件" />
        )}
      </Card>
    </div>
  );
}
