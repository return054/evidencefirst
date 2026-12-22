export type StepName = "planner" | "analyst" | "reviewer";

export interface StepEvent {
  step: StepName;
  status: "running" | "done";
  round?: number;
  label?: string;
  decision?: string;
}

export interface LogEvent {
  text: string;
  tag?: string;
}

export interface Review {
  decision?: string;
  findings?: Array<Record<string, unknown>>;
  final_answer?: string;
}

export interface Analysis {
  findings?: Array<{ title: string; description: string; evidence_ids?: string[] }>;
  reconciliation?: {
    metrics?: Record<string, number>;
    quality_counts?: Record<string, number>;
    dedup?: Record<string, number>;
  };
  category_breakdown?: Array<{ category: string; sales: number; items: number }>;
  status_breakdown?: Array<{ status: string; count: number }>;
  hash_records?: Array<{ file: string; sha256: string }>;
  independent_recalc?: { matches?: boolean };
  evidence_references?: string[];
}

export interface ResultEvent {
  mode: string;
  naive: boolean;
  task?: Record<string, unknown>;
  analysis?: Analysis;
  review?: Review;
}

export interface StreamHandlers {
  step?: (e: StepEvent) => void;
  log?: (e: LogEvent) => void;
  result?: (e: ResultEvent) => void;
  error?: (e: { message: string }) => void;
  done?: () => void;
}
