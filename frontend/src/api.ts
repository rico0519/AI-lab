export type QueryMode = "hybrid" | "keyword" | "semantic";

export interface Health {
  whisper: boolean;
  semantic: boolean;
  ollama_configured: boolean;
  admin_key_required: boolean;
}

export interface Course {
  id: string;
  title: string;
  recording_count: number;
}

export interface Lecture {
  id: string;
  title: string;
  duration_ms: number;
  created_at: string;
}

export interface Clip {
  id: string;
  start_ms: number;
  end_ms: number;
  text: string;
}

export interface Hit extends Clip {
  lecture_id: string;
  lecture_title: string;
  score: number;
  keyword_score: number | null;
  semantic_score: number | null;
}

export interface SearchResponse {
  mode: QueryMode;
  results: Hit[];
  answer: { text: string; segment_ids: string[] } | null;
  answer_unavailable: boolean;
}

export interface ManagedLecture extends Lecture {
  course_id: string;
  course_title: string;
  status: "queued" | "processing" | "ready" | "failed";
  progress: number;
  published: number;
  error: string | null;
  source_name: string;
  segment_count: number;
  processing_ms: number;
}

export interface EditableClip extends Clip {
  original: string;
  revision: number;
}

export interface Edit {
  id: number;
  segment_id: string;
  revision: number;
  old_text: string;
  new_text: string;
  created_at: string;
}

export async function request<T>(path: string, options: RequestInit = {}, key = ""): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (key) headers.set("Authorization", "Bearer " + key);
  const response = await fetch("/api" + path, { ...options, headers });
  const body = await response.json();
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "輸入內容有誤或服務忙碌。");
  }
  return body as T;
}

export function stamp(ms: number) {
  const total = Math.floor(ms / 1000);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor(total / 60) % 60;
  const seconds = String(total % 60).padStart(2, "0");
  return (hours ? hours + ":" : "") + String(minutes).padStart(2, "0") + ":" + seconds;
}

export function message(error: unknown) {
  return error instanceof Error ? error.message : "操作失敗，請再試一次。";
}
