import { useQuery } from "@tanstack/react-query";
import { Card, Col, Collapse, Empty, Row, Statistic } from "antd";
import { evalsSummary } from "../services/api";
import { useI18n } from "../i18n";

export default function Evaluation() {
  const { t } = useI18n();
  const evals = useQuery({ queryKey: ["evals"], queryFn: evalsSummary });
  const data = (evals.data || {}) as Record<string, any>;
  const results = (data.result_files || []) as Array<Record<string, any>>;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <Row gutter={16}>
        <Col span={12}>
          <Card size="small" className="glass-card">
            <Statistic title={t("eval.caseCount")} value={Number(data.case_count || 0)} />
          </Card>
        </Col>
        <Col span={12}>
          <Card size="small" className="glass-card">
            <Statistic title={t("eval.resultFiles")} value={results.length} />
          </Card>
        </Col>
      </Row>
      <Card size="small" className="glass-card" title={t("eval.recent")}>
        {results.length ? (
          <Collapse
            size="small"
            items={results.map((r, i) => ({
              key: String(i),
              label: (r.file as string) || `${t("eval.resultItem")} ${i + 1}`,
              children: <pre className="json">{JSON.stringify(r, null, 2)}</pre>,
            }))}
          />
        ) : (
          <Empty description={t("eval.empty")} />
        )}
      </Card>
    </div>
  );
}
