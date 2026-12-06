export type Stage = "student" | "post_opt" | "stem_opt" | "h1b" | "green_card";

export interface Profile {
  stage: Stage;
  is_stem: boolean;
  program_end_date: string | null;
  opt_recommendation_date: string | null;
  opt_start_date: string | null;
  opt_end_date: string | null;
  stem_start_date: string | null;
  stem_end_date: string | null;
  status_end_date: string | null;
  passport_expiry: string | null;
  reminder_days: number[];
  email_reminders: boolean;
}
export interface Me { email: string; created_at: string; profile: Profile }

export interface Deadline {
  key: string; id?: number; title: string; due: string; days_left: number;
  urgency: "past" | "urgent" | "soon" | "later";
  category: string; kind: "deadline" | "opens" | "milestone" | "heads_up";
  detail: string; basis: string; link: string; approximate: boolean; mine: boolean; done?: boolean;
}
export interface Unemployment {
  used: number; limit: number; left: number; unemployed_today: boolean;
  limit_reached_on: string | null; status: "ok" | "watch" | "danger" | "over"; starts: string; note: string;
}
export interface HeadsUp {
  id: string; title: string; status: string; summary: string; effect_on_dates: string; as_of: string; link: string;
}
export interface Timeline {
  today: string; rules_as_of: string; stage: Stage; deadlines: Deadline[]; next: Deadline | null;
  unemployment: Unemployment | null; heads_up: HeadsUp[]; disclaimer: string;
}
export interface Employment { id: number; employer: string; start_date: string; end_date: string | null; hours_per_week: number }
export interface MyDeadline { id: number; title: string; due_date: string; notes: string; done: boolean }

export interface PathStep {
  id: string; stage: Stage; title: string; length: string; summary: string;
  you_do: string[]; watch_out: string[]; sources: { title: string; url: string }[];
}
export interface Pathway {
  title: string; intro: string; last_reviewed: string; rules_as_of: string; steps: PathStep[];
  other_options: { title: string; items: string[]; note: string };
}

export interface RouteInfo {
  id: string; group: string; name: string; short: string; fits: string; requirements: string[];
  who_files: string; steps: string[]; timeline: string; risks: string[]; ask_a_lawyer: string[];
  compare: Record<string, string>; sources: { title: string; url: string }[]; last_checked: string;
}
export interface RoutesGuide {
  title: string; intro: string; last_reviewed: string; disclaimer: string;
  groups: { id: string; title: string; note: string }[];
  compare_columns: { key: string; label: string }[];
  routes: RouteInfo[];
  visa_bulletin: { title: string; text: string; url: string };
}

export interface StartStep {
  id: string; title: string; summary: string; you_do: string[]; path_notes: string[]; watch_out: string[];
  sources: { title: string; url: string }[]; last_checked: string;
  start_by: string | null; finish_by: string | null; status: "past" | "now" | "later" | null;
  days_to_finish: number | null; key_date: { label: string; date: string } | null;
}
export interface StartGuide {
  title: string; intro: string; disclaimer: string; date_note: string; last_reviewed: string;
  paths: { id: "bachelor" | "master"; title: string; summary: string }[];
  path: "bachelor" | "master"; term_start: string | null; steps: StartStep[];
}

export interface NewsItem {
  document_number: string; title: string; abstract: string; type: string;
  status: "proposed" | "final" | "notice" | "order"; agencies: string; publication_date: string;
  html_url: string; pdf_url: string; comments_close_on: string | null; comment_open: boolean;
  days_to_comment_close: number | null; effective_on: string | null; topics: string[];
  topic_labels: string[]; affects_you: boolean;
}
export interface NewsList { items: NewsItem[]; total: number; topics: Record<string, string>; last_synced: string | null; source: string }
export interface Note { id: number; kind: string; title: string; body: string; link: string; created_at: string; read: boolean }

const KEY = "dg_token";
let memory: string | null = null;
let onUnauthorized: (() => void) | null = null;

export function getToken(): string | null {
  try { return localStorage.getItem(KEY) ?? memory; } catch { return memory; }
}
export function setToken(token: string | null): void {
  memory = token;
  try { if (token) localStorage.setItem(KEY, token); else localStorage.removeItem(KEY); } catch { /* storage blocked */ }
}
export function setUnauthorizedHandler(fn: (() => void) | null): void { onUnauthorized = fn; }

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}

function messageFrom(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const parts = detail.map((d) => (d && typeof d === "object" && "msg" in d
      ? String((d as { msg: unknown }).msg).replace(/^Value error, /, "") : "")).filter(Boolean);
    if (parts.length) return parts.join(" ");
  }
  return fallback;
}

export async function api<T>(path: string, opts: { method?: string; body?: unknown; auth?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token && opts.auth !== false) headers["Authorization"] = `Bearer ${token}`;
  let res: Response;
  try {
    res = await fetch(`/api/v1${path}`, {
      method: opts.method ?? "GET", headers, body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (res.status === 401 && token && opts.auth !== false) onUnauthorized?.();
  if (res.status === 204) return undefined as T;
  let data: unknown = null;
  try { data = await res.json(); } catch { /* not JSON */ }
  if (!res.ok) {
    const detail = data && typeof data === "object" && "detail" in data ? (data as { detail: unknown }).detail : null;
    throw new ApiError(res.status, messageFrom(detail, `Something went wrong (${res.status}).`));
  }
  return data as T;
}
