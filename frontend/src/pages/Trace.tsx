import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, Empty, Select, Tag, Timeline } from "antd";
import { listRuns, runTrace } from "../services/api";
import { useI18n } from "../i18n";

export default function Trace() {
  const { t } = useI18n();
  const runs = useQuery({ queryKey: ["runs"], queryFn: listRuns });
  const [file, setFile] = useState<string | undefined>();
  const trace = useQuery({
    queryKey: ["trace", file],
    queryFn: () => runTrace(file!),
    enabled: !!file,
  });

  const events = useMemo(() => {
    return (trace.data?.lines || [])
      .map((l) => {
        try {
          return JSON.parse(l);
        } catch {
          return null;
        }
      })
      .filter(Boolean) as Array<{ ts?: string; step?: string; payload?: any }>;
  }, [trace.data]);

  return (
    <Card
      size="small"
      className="glass-card"
      title={t("ev.traceTitle")}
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
        <Empty description={t("ev.pickTrace")} />
      ) : (
        <Timeline
          items={events.map((e, i) => ({
            color: String(e.step || "").startsWith("REVIEWER") ? "purple" : "blue",
            children: (
              <div key={i}>
                <Tag>{e.step}</Tag>
                <span style={{ color: "#8fa5c8" }}>{e.ts}</span>
              </div>
            ),
          }))}
        />
      )}
    </Card>
  );
}
