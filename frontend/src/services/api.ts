import type { ResultEvent, StreamHandlers } from "../types";

export interface RunParams {
  question: string;
  caseName: string;
  naive: boolean;
  uploadId?: string;
}

export async function streamRun(params: RunParams, handlers: StreamHandlers): Promise<void> {
  const q = new URLSearchParams({
    question: params.question,
    case: params.caseName,
    naive: params.naive ? "1" : "0",
  });
  if (params.uploadId) q.set("upload_id", params.uploadId);

  const resp = await fetch(`/api/stream?${q.toString()}`);
  if (!resp.ok || !resp.body) throw new Error(`请求失败：${resp.status}`);

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      let event = "message";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      if (!data || data === "{}") continue;
      const payload = JSON.parse(data);
      if (event === "step") handlers.step?.(payload);
      else if (event === "log") handlers.log?.(payload);
      else if (event === "result") handlers.result?.(payload as ResultEvent);
      else if (event === "error") handlers.error?.(payload);
      else if (event === "done") handlers.done?.();
    }
  }
}

export async function uploadCsv(files: Record<string, string>): Promise<{ case_id: string; files: string[] }> {
  const resp = await fetch("/api/upload", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ files }),
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "上传失败");
  return data;
}

export async function chat(messages: Array<{ role: string; content: string }>, context?: string): Promise<string> {
  const resp = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ messages, context: context || "" }),
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "请求失败");
  return data.reply;
}

export interface Dataset {
  key: string;
  name: string;
  files: Record<string, number>;
  total_rows: number;
}

export interface RunMeta {
  file: string;
  decision?: string;
  label: string;
  ts: string;
}

async function getJson<T>(url: string): Promise<T> {
  const resp = await fetch(url);
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "请求失败");
  return data;
}

export function listDatasets(): Promise<{ datasets: Dataset[] }> {
  return getJson("/api/datasets");
}

export function datasetProfile(key: string): Promise<Record<string, unknown>> {
  return getJson(`/api/datasets/${encodeURIComponent(key)}/profile`);
}

export function listRuns(): Promise<{ runs: RunMeta[] }> {
  return getJson("/api/runs");
}

export function runDetail(file: string): Promise<Record<string, unknown>> {
  return getJson(`/api/runs/${encodeURIComponent(file)}`);
}

export function runTrace(file: string): Promise<{ lines: string[] }> {
  return getJson(`/api/runs/${encodeURIComponent(file)}/trace`);
}

export function evalsSummary(): Promise<Record<string, unknown>> {
  return getJson("/api/evals/summary");
}

export function genericSamples(): Promise<{ samples: string[] }> {
  return getJson("/api/generic/samples");
}

export function genericFiles(id: string): Promise<{ files: string[] }> {
  return getJson(`/api/generic/files?gid=${encodeURIComponent(id)}`);
}

export function genericProfile(id: string, file: string): Promise<Record<string, any>> {
  return getJson(`/api/generic/profile?gid=${encodeURIComponent(id)}&file=${encodeURIComponent(file)}`);
}

export async function genericUpload(files: Record<string, string>): Promise<{ id: string; files: string[] }> {
  const resp = await fetch("/api/generic/upload", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ files }),
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "上传失败");
  return data;
}

export async function genericAnalyze(gid: string, file: string, question: string, context?: string): Promise<Record<string, any>> {
  const resp = await fetch("/api/generic/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ gid, file, question, context: context || "" }),
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "分析失败");
  return data;
}
