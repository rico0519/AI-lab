export type AgentRole = "agent_a" | "agent_b";
export type AdminRole = "supervisor" | "it";
export type Role = AgentRole | AdminRole;

export const roleNames: Record<Role, string> = {
  agent_a: "客服 A",
  agent_b: "客服 B",
  supervisor: "客服主管",
  it: "IT 管理員",
};

export function isAgent(role: Role | null): role is AgentRole {
  return role === "agent_a" || role === "agent_b";
}

export type Info = {
  name: string;
  demo: boolean;
  examples: string[];
  semantic: boolean;
  generation: boolean;
};

export type Session = { role: Role | null; demo: boolean; customer_ids: string[] };

export type Citation = {
  id: number;
  title: string;
  reference: string;
  version: number;
  published_at: string | null;
  customer_id: string;
  ticket_id: string;
  record_at: string;
};

export type Source = Citation & {
  body: string;
  prompt: string;
  tags: string[];
  revision: number;
  state: "draft" | "published" | "archived";
};

export type Part = {
  question: string;
  status: "answered" | "unresolved" | "restricted";
  method: "excerpt" | "ollama" | null;
  answer: string;
  source: Citation | null;
};

export type Workbench = {
  role: AdminRole;
  sources: Source[];
  customers: { id: string; label: string }[];
  grants: { role: AgentRole; customer_ids: string[] }[];
};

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
    if (response.status === 422) throw new Error("請確認必填欄位和資料格式。");
    throw new Error(fallback);
  }
  return data as T;
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "目前無法完成操作，請稍後再試。";
}

export function recordTime(value: string) {
  return value.slice(0, 16).replace("T", " ");
}
