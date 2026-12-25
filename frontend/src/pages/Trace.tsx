import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, Empty, Select, Tag, Timeline } from "antd";
import { listRuns, runTrace } from "../services/api";

export default function Trace() {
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
      title="执行追踪"
      extra={
        <Select
          style={{ width: 320 }}
          placeholder="选择运行记录"
          value={file}
          onChange={setFile}
          options={(runs.data?.runs || []).map((r) => ({ label: r.file, value: r.file }))}
        />
      }
    >
      {!file ? (
        <Empty description="选择一次运行记录查看追踪" />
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
