import type { CourseLessonData } from './course';
import type { Misconception } from './remediation';

export type User = {
  id: string;
  name: string;
  username: string | null;
  guest: boolean;
  has_avatar?: boolean;
  avatar_version?: string | null;
};
export type Exercise = {
  chapter_id?: string;
  id: string;
  title: string;
  topic: string;
  concept_id: string;
  prompt: string;
  latex: string;
  difficulty: string;
  minutes: number;
  sample_steps: string[];
  input_help: string;
  matrices?: { A?: number[][] };
  goal: string;
  kind: string;
};
export type Step = {
  index: number;
  text: string;
  interpreted_as?: string;
  chain_position?: number;
  status: string;
  reason: string;
  confidence: number;
  channel: string;
  concept_id: string;
};
export type VerifiedWalk = {
  title: string;
  rows: {label: string; value: string}[];
  why: string;
  question: string;
  options: string[];
  correct: number;
  explain: string;
};
export type ProcessCoach = {
  version: number;
  process: 'supported'|'gap'|'coincidence'|'result_only'|'uncertain'|'error'|'in_progress';
  kind: string;
  label: string;
  detail: string;
  walk?: VerifiedWalk;
  equations?: { independent:number; needed:number; lines:number[]; repeated:number[] };
  choices?: { value:string; line:number }[];
  feedback?: string;
  probe?: {question:string; attempts:number; first_correct:boolean|null; solved:boolean};
};
export type Diagnosis = {
  coach?: ProcessCoach;
  final_check?: {index: number; correct: boolean};
  status: string;
  first_issue: number | null;
  steps: Step[];
  summary: string;
  confidence_note: string;
  semantic: { enabled: boolean; state: string; note?: string };
};
export type Citation = {
  id: string;
  title: string;
  source: string;
  section: string;
  text: string;
  document?: {
    id: string;
    name: string;
    page: number;
    excerpt: string;
    note: string;
  };
};
export type Hint = {
  level: number;
  text: string;
  citation: Citation;
  at: string;
};
export type Session = {
  id: string;
  exercise_id: string;
  title: string;
  input_mode: string;
  upload_id: string | null;
  steps: string[];
  diagnosis: Diagnosis;
  max_hint: number;
  total_hints?: number;
  hints: Hint[];
  created_at: string;
  updated_at: string;
  last_submitted_at?: string;
  revision_count: number;
  revisions: { steps: string[]; diagnosis: Diagnosis; hints?: Hint[]; at: string }[];
  appeals: { reason: string; at: string; status: string }[];
};
export type Variant = {
  grid_shape?: [rows:number, columns:number | null];
  teaching_example?: boolean;
  id: string;
  session_id: string;
  title: string;
  exercise_id: string;
  concept_id: string;
  instruction: string;
  latex: string;
  attempts: number;
  completed: boolean;
  first_correct: boolean | null;
  due_at: string | null;
  is_retest: boolean;
};
export type Progress = {
  learning?: { supported:number; result_only:number; hint_attempted:number; hint_repaired:number;
    probe_attempted:number; probe_first:number };
  excludes_samples?: boolean;
  sessions: number;
  corrected: number;
  independent_correct: number;
  independent_attempted: number;
  retest_correct: number;
  retest_attempted: number;
  due_count: number;
  hint_count: number;
  note: string;
  concepts: {
    id: string;
    title: string;
    sessions: number;
    issues: number;
    hints: number;
    independent_correct: number;
    independent_attempted: number;
  }[];
  week: { date: string; count: number }[];
};
export type KnowledgeGuide = {
  intuition: string;
  application: string;
  notation: {symbol:string;meaning:string}[];
  rules: {title:string;condition:string;formula:string;explanation:string}[];
  counterexample: {claim:string;prompt:string;given:string;result:string;explanation:string};
  method: string[];
  connections: {id:string;reason:string}[];
};
export type Knowledge = {
  misconception?: Misconception;
  synthesis_ids?: string[];
  chapter_id?: string;
  prerequisites?: string[];
  course?: CourseLessonData;
  extension?: KnowledgeExtension;
  guide?: KnowledgeGuide;
  lesson?: {
    aims: string[];
    prerequisites: string;
    example: {title:string;prompt:string;latex:string;steps:{formula:string;reason:string}[]};
    questions:{question:string;options:string[];answer:number;explanation:string}[];
    faqs:{question:string;answer:string}[];
    formats:string[];
    practice:string[];
  };
  id: string;
  title: string;
  section: string;
  body: string;
  formula: string;
  source: string;
  related: string[];
};
export type TransferQuestion = {
  id?: string; level?: '基础'|'应用'|'迁移'; question: string; options: string[];
  answer: number; explanation: string; reference: number; formula?: string;
};
export type KnowledgeExtension = {
  title: string; intro: string;
  principles: {title:string;condition:string;formula:string;reasoning:string[]}[];
  cases: {id:string;title:string;prompt:string;given:string;steps:{formula:string;reason:string}[];takeaway:string}[];
  questions: (TransferQuestion & {id:string;level:'基础'|'应用'|'迁移'})[];
  repair: TransferQuestion;
  checklist: string[];
  practice: string[];
  sources: {title:string;url:string;question:string}[];
};
export type Document = {
  id: string;
  name: string;
  pages: number;
  created_at: string;
};
export type Health = {
  ok: boolean;
  chapter: string;
  providers: {
    text_ocr_installed: boolean;
    formula_ocr_installed: boolean;
    formula_ocr_isolated?: boolean;
    text_ocr_loaded: boolean;
    formula_ocr_loaded: boolean;
    semantic: { enabled: boolean; ready: boolean; model: string };
  };
  retention_days: number;
};
export type OCRReview = {
  kind: 'lookalikes' | 'double-index' | 'missing-denominator' | 'handwriting';
  prompt: string;
  candidate?: string;
  choices?: string[];
  fragment?: string;
  check_prefix?: boolean;
};

export type OCRResult = {
  review?: OCRReview;
  text: string;
  steps: string[];
  lines: { text: string; confidence: number; uncertain: boolean; raw_text?: string; joined?: boolean; region?: number[]; check_symbols?: boolean;
    kind?: 'formula' | 'margin';
    placement?: 'side' | 'between';
    notes?: { kind: 'formula' | 'margin'; placement?: 'side' | 'between'; region: number[]; text: string }[];
  }[];
  engine: string;
  note: string;
  warnings?: string[];
  alternatives?: { label: string; text: string }[];
  case_alternative?: string;
};
export type Job = {
  id: string;
  status: string;
  error?: string;
  result?: OCRResult;
};

const defaultBase = typeof document === "undefined" ? "" : (document.querySelector<HTMLMetaElement>('meta[name="coach-api-base"]')?.content || "");
const TOKEN = "stuck-coach-token";
const SERVER = "stuck-coach-server";
// Keep a tab usable when the browser blocks storage (private mode, WebView
// policy, or a full quota). Identity checks still use localStorage whenever
// it works, so a new account or server in another tab is never borrowed.
const memory = new Map<string, string>();
let localStorageAvailable = true;
function stored(key: string) {
  if (localStorageAvailable) {
    try {
      const value = localStorage.getItem(key) || "";
      memory.set(key, value);
      return value;
    } catch {
      localStorageAvailable = false;
    }
  }
  return memory.get(key) || "";
}
function store(key: string, value: string) {
  memory.set(key, value);
  if (!localStorageAvailable) return;
  try {
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
  } catch {
    localStorageAvailable = false;
    // The in-memory session stays valid. Avoid resurrecting an older token or
    // server after a reload by removing the value this write tried to replace.
    try { localStorage.removeItem(key); } catch { /* no persistent storage */ }
  }
}
let activeToken = stored(TOKEN);
let activeServer = stored(SERVER);
export const token = () => activeToken;
export const setToken = (value: string) => {
  activeToken = value;
  store(TOKEN, value);
};
export const backend = () => activeServer;
type Connection = { token: string; server: string };
function assertConnection(connection: Connection) {
  if (
    connection.token !== activeToken || connection.server !== activeServer ||
    stored(TOKEN) !== connection.token || stored(SERVER) !== connection.server
  ) throw new APIError(409, "账号或服务已在其他窗口切换，请刷新页面后继续。");
}
function connection(): Connection {
  const current = { token: activeToken, server: activeServer };
  assertConnection(current);
  return current;
}
export function watchIdentityChanges(onChange: () => void) {
  const check = () => {
    if (stored(TOKEN) !== activeToken || stored(SERVER) !== activeServer) onChange();
  };
  const listener = (event: StorageEvent) => {
    if (event.key === TOKEN || event.key === SERVER || event.key === null) {
      check();
    }
  };
  window.addEventListener("storage", listener);
  window.addEventListener("focus", check);
  window.addEventListener("pageshow", check);
  return () => {
    window.removeEventListener("storage", listener);
    window.removeEventListener("focus", check);
    window.removeEventListener("pageshow", check);
  };
}
export const bundledApp = typeof window !== "undefined" && window.location?.origin === "https://appassets.androidplatform.net";
export const cloudBackend = "https://112.126.95.49/kadian";

function normalizeBackend(value: string) {
  const input = value.trim();
  if (!input && !bundledApp) return "";
  const invalid = new Error("请只填写以 http:// 或 https:// 开头的服务地址，可含项目路径。请移除说明文字、引号和查询参数。");
  if (!/^https?:\/\/[^/]/i.test(input) || /[\s\\?#]/.test(input)) throw invalid;
  let url: URL;
  try { url = new URL(input); } catch { throw invalid; }
  if (url.username || url.password || !/^\/(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_-]*$/.test(url.pathname)) throw invalid;
  if (bundledApp && url.origin === window.location.origin) throw invalid;
  const cleaned = url.origin + url.pathname.replace(/\/+$/, "");
  return cleaned === window.location?.origin + defaultBase ? "" : cleaned;
}

// Probe the candidate without sending the current user's identity. Only the
// confirmed action below may replace the active service and end the session.
export async function prepareBackend(value: string) {
  const previous = connection();
  const cleaned = normalizeBackend(value);
  if (cleaned === previous.server) return null;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch((cleaned || defaultBase) + "/api/health", {
      credentials: "omit", redirect: "error", cache: "no-store", signal: controller.signal,
    });
    const health = response.ok && await response.json();
    if (health?.ok !== true || !health.providers?.semantic || !health.version || !health.retention_days)
      throw new Error();
  } catch {
    throw new Error("未能连接到卡点教练，请检查服务地址和网络。当前账号和草稿已保留。");
  } finally {
    clearTimeout(timer);
  }
  assertConnection(previous);
  return {
    address: cleaned || window.location.origin + defaultBase,
    apply() {
      assertConnection(previous);
      store(SERVER, cleaned);
      activeServer = cleaned;
      setToken("");
    },
  };
}
export class APIError extends Error {
  constructor(
    public status: number,
    message: string,
    public readonly check?: unknown,
    public readonly retryAfter?: number,
  ) {
    super(message);
  }
}
export async function startGuest() {
  const identity = await api<{token: string; user: User}>("/auth/guest", "POST", {name: "同学"});
  if (!identity?.user?.guest || typeof identity.token !== "string" || !identity.token) {
    throw new Error("未能建立访客空间，请重试。");
  }
  setToken(identity.token);
}
export async function api<T>(
  path: string,
  method = "GET",
  data?: unknown,
): Promise<T> {
  const current = connection();
  const form = data instanceof FormData;
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 70000);
  try {
    const response = await fetch((current.server || defaultBase) + "/api" + path, {
      method,
      headers: {
        ...(current.token ? { Authorization: "Bearer " + current.token } : {}),
        ...(!form && data !== undefined
          ? { "Content-Type": "application/json" }
          : {}),
      },
      body: data === undefined ? undefined : form ? data : JSON.stringify(data),
      signal: controller.signal,
    });
    assertConnection(current);
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      assertConnection(current);
      const detail =
        typeof body?.detail === "string"
          ? body.detail
          : Array.isArray(body?.detail)
            ? body.detail.map((d: { msg: string }) => d?.msg).filter(Boolean).join("；") || "请求失败，请重试。"
            : response.status === 429 ? "当前网络请求较多，请稍后再试。" : "请求失败，请重试。";
      const retry = response.status === 429 ? response.headers?.get("Retry-After") : null;
      throw new APIError(response.status, detail,
        path === "/ai-chat" && response.status === 502 ? body?.check : undefined,
        retry && /^\d{1,3}$/.test(retry) && Number(retry) > 0 && Number(retry) <= 300 ? Number(retry) : undefined);
    }
    const result = (await response.json()) as T;
    assertConnection(current);
    return result;
  } catch (error) {
    if (error instanceof APIError) throw error;
    throw new Error(
      "未能连接学习服务。请检查网络连接及账号设置中的服务地址。",
    );
  } finally {
    clearTimeout(timeout);
  }
}
type StudyState = {
  progress: Progress;
  sessions: Session[];
  variants: Variant[];
  documents: Document[];
};

export async function loadStudyState(): Promise<StudyState> {
  const source = connection();
  let state: StudyState;
  try {
    state = await api<StudyState>("/study-state");
  } catch (error) {
    // Only older supported servers need the four independent endpoints.
    // Retrying temporary failures or rate limits here would amplify them.
    if (!(error instanceof APIError) || ![404, 405].includes(error.status)) throw error;
    assertConnection(source);
    const [progress, sessions, variants, documents] = await Promise.all([
      api<Progress>("/progress"),
      api<Session[]>("/sessions"),
      api<Variant[]>("/variants"),
      api<Document[]>("/documents"),
    ]);
    state = { progress, sessions, variants, documents };
  }
  assertConnection(source);
  if (!Number.isInteger(state?.progress?.sessions) ||
      !Array.isArray(state.progress.concepts) || !Array.isArray(state.progress.week) ||
      !Array.isArray(state.sessions) || !Array.isArray(state.variants) || !Array.isArray(state.documents)) {
    throw new Error("学习记录不完整，请稍后刷新。");
  }
  return state;
}

export async function privateFile(path: string): Promise<string> {
  const current = connection();
  const response = await fetch((current.server || defaultBase) + "/api" + path, {
    headers: { Authorization: "Bearer " + current.token },
  });
  if (!response.ok) throw new Error("文件无法打开，可能已过期或被删除。");
  const blob = await response.blob();
  assertConnection(current);
  return URL.createObjectURL(blob);
}
export function saveJSON(data: unknown, name: string) {
  connection();
  const json = JSON.stringify(data, null, 2);
  if (nativeShare(name, "application/json", new TextEncoder().encode(json)))
    return;
  const url = URL.createObjectURL(
    new Blob([json], { type: "application/json;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 2000);
}
export function nativeShare(
  name: string,
  mime: string,
  bytes: Uint8Array,
): boolean {
  const bridge = (
    window as Window & {
      CoachFiles?: {
        share: (name: string, mime: string, base64: string) => void;
      };
    }
  ).CoachFiles;
  if (!bridge) return false;
  let binary = "";
  for (let i = 0; i < bytes.length; i += 8192)
    binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
  bridge.share(name, mime, btoa(binary));
  return true;
}
export async function shareOrOpenFile(
  path: string,
  name: string,
  mime: string,
  page = 1,
): Promise<void> {
  const current = connection();
  const response = await fetch((current.server || defaultBase) + "/api" + path, {
    headers: { Authorization: "Bearer " + current.token },
  });
  if (!response.ok) throw new Error("文件无法打开，可能已过期或被删除。");
  const blob = await response.blob();
  const bytes = new Uint8Array(await blob.arrayBuffer());
  assertConnection(current);
  if (nativeShare(name, mime, bytes)) return;
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url + (mime === "application/pdf" ? "#page=" + page : "");
  if (mime === "application/pdf") {
    anchor.target = "_blank";
    anchor.rel = "noopener";
  } else anchor.download = name;
  anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 60000);
}
