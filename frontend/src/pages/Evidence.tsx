import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, Descriptions, Empty, List, Select, Tag } from "antd";
import { listRuns, runDetail } from "../services/api";
import { useI18n } from "../i18n";

export default function Evidence() {
  const { t } = useI18n();
  const runs = useQuery({ queryKey: ["runs"], queryFn: listRuns });
  const [file, setFile] = useState<string | undefined>();
  const detail = useQuery({
    queryKey: ["run", file],
    queryFn: () => runDetail(file!),
    enabled: !!file,
  });

  const data = (detail.data || {}) as Record<string, any>;
  const evidence = (data.evidence || []) as Array<Record<string, any>>;
  const hashes = (data.analysis?.hash_records || []) as Array<{ file: string; sha256: string }>;

  return (
    <Card
      size="small"
      className="glass-card"
      title={t("ev.title")}
      extra={
        <Select
          style={{ width: 320 }}
          placeholder={t("ev.selectRun")}
          value={file}
          onChange={setFile}
          options={(runs.data?.runs || []).map((r) => ({ label: r.file, value: r.file }))}
        />
      }
    >
      {!file ? (
        <Empty description={t("ev.pickEvidence")} />
      ) : (
        <>
          <List
            size="small"
            dataSource={evidence}
            renderItem={(e) => (
              <List.Item>
                <List.Item.Meta
                  title={<span><Tag color="cyan">{e.evidence_id}</Tag>{e.source}</span>}
                  description={e.description}
                />
                <Tag color="green">{e.verification_status}</Tag>
              </List.Item>
            )}
          />
          <Descriptions size="small" column={1} style={{ marginTop: 12 }}>
            {hashes.map((h) => (
              <Descriptions.Item key={h.file} label={h.file}>
                {h.sha256}
              </Descriptions.Item>
            ))}
          </Descriptions>
        </>
      )}
    </Card>
  );
}
