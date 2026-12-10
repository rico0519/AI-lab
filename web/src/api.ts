export type Role = "assistant" | "teacher";

export type Info = {
  course: string;
  demo: boolean;
  examples: string[];
  semantic: boolean;
  generation: boolean;
};

export type Citation = {
  id: number;
  title: string;
  reference: string;
  version: number;
  published_at: string | null;
};

export type Source = Citation & {
  body: string;
  prompt: string;
  tags: string[];
  issue_id: number | null;
  revision: number;
  series: string;
  state: "draft" | "published" | "archived";
};

export type Part = {
  question: string;
  status: "answered" | "unresolved";
  method: "excerpt" | "ollama" | null;
  answer: string;
  source: Citation | null;
};

export type Issue = {
  id: number;
  question: string;
  count: number;
  status: "open" | "resolved";
  draft_id: number | null;
};

export type Workbench = { role: Role; issues: Issue[]; sources: Source[] };

export async function api<T>(path: string, method = "GET", body?: object): Promise<T> {
  const response = await fetch("/api" + path, {
    method,
    cache: "no-store",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const fallback = "目前無法完成操作，請稍後再試。";
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    if (typeof detail === "string") throw new Error(detail);
    if (response.status === 422) throw new Error("請確認必填欄位、內容長度和搜尋詞格式。");
    throw new Error(fallback);
  }
  return data as T;
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "目前無法完成操作，請稍後再試。";
}
