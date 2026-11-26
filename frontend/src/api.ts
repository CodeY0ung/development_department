// 백엔드 API 계약(PLAN.md 5장). 아직 구현되지 않은 엔드포인트는 404로 응답하며, 화면은 이를 그대로 알려 준다.

export type Source = "manual" | "github" | "saved_sample" | "golden";

export interface IssueSample {
  source: Source;
  number: number | null;
  title: string;
  body: string;
  url: string | null;
}

export type StageName = "classify" | "extract" | "score" | "link_answer";
export type StageStatus = "pending" | "running" | "done" | "failed" | "skipped";

export interface StageView {
  stage: StageName;
  status: StageStatus;
}

export interface KnownIssueRef {
  number: number;
  title: string;
  url: string;
}

export interface InquiryView {
  public_id: string;
  title: string;
  body: string;
  source: Source;
  source_number: number | null;
  source_url: string | null;
  status: "queued" | "processing" | "done" | "failed";
  escalated: boolean;
  feedback: "helpful" | "not_helpful" | null;
  stages: StageView[];
  answer: string | null;
  cited_issues: KnownIssueRef[];
  missing_questions: string[];
  notice: string | null;
}

export interface ConsoleItem {
  public_id: string;
  title: string;
  source: Source;
  status: InquiryView["status"];
  created_at: string | null;
  classify: string | null;
  escalated: boolean;
  feedback: "helpful" | "not_helpful" | null;
}

export interface ToolCallView {
  seq: number;
  name: string;
  args: unknown;
  result: unknown;
}

export interface StageDetail {
  stage: string;
  status: string;
  upstream: Record<string, unknown> | null;
  output: Record<string, unknown> | null;
  prompt_version: string | null;
  in_tok: number;
  out_tok: number;
  cache_read_tok: number;
  latency_ms: number;
  error: string | null;
  tool_calls: ToolCallView[];
}

export interface ConsoleDetail {
  public_id: string;
  title: string;
  body: string;
  source: Source;
  source_number: number | null;
  source_url: string | null;
  status: string;
  created_at: string | null;
  run: { status: string; pipeline_version: string; error: string | null } | null;
  stages: StageDetail[];
  answer: string | null;
  cited_issues: KnownIssueRef[];
  missing_questions: string[];
  notice: string | null;
  feedback: "helpful" | "not_helpful" | null;
  escalations: { requested_at: string; resolved_at: string | null }[];
}

export interface Notification {
  kind: "escalated" | "new";
  public_id: string;
  title: string;
  at: string;
}

export interface Me {
  id: number;
  email: string;
  nickname: string;
  role: "user" | "team" | "fde" | "admin";
}

export interface BoardItem {
  public_id: string;
  title: string;
  source: Source;
  status: InquiryView["status"];
  created_at: string | null;
  board_label: string | null;
  author: string;
  classify_pred: string | null;
  eval: boolean;
  answer_preview: string | null;
}

export interface EvalRow {
  version: string;
  task: string;
  pred: unknown;
  correct: boolean;
}

export interface BoardDetail {
  public_id: string;
  title: string;
  body: string;
  source: Source;
  source_url: string | null;
  status: string;
  board_label: string | null;
  author: string;
  answer: string | null;
  cited_issues: KnownIssueRef[];
  missing_questions: string[];
  eval_results: EvalRow[];
  eval_reference: { cls: string | null; os?: string; symptom?: string } | null;
}

export interface MyInquiry {
  public_id: string;
  title: string;
  status: string;
  visibility: "public" | "private" | "hidden";
  board_label: string | null;
  created_at: string | null;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError(0, "서버에 연결하지 못했습니다. 백엔드가 켜져 있는지 확인해 주세요.");
  }
  if (!res.ok) {
    let detail: string | null = null;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      /* 본문이 JSON이 아니면 기본 메시지 */
    }
    if (detail) throw new ApiError(res.status, detail);
    if (res.status === 404) throw new ApiError(404, "백엔드 API가 아직 준비되지 않았습니다(404).");
    throw new ApiError(res.status, `요청이 실패했습니다(${res.status}).`);
  }
  return (await res.json()) as T;
}

export const api = {
  sample: () => request<IssueSample>("/github/sample"),
  createInquiry: (title: string, body: string) =>
    request<{ public_id: string }>("/inquiries", { method: "POST", body: JSON.stringify({ title, body }) }),
  register: (email: string, password: string, nickname: string) =>
    request<Me>("/auth/register", { method: "POST", body: JSON.stringify({ email, password, nickname }) }),
  login: (email: string, password: string) =>
    request<Me>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  logout: () => request<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  devRoles: () => request<{ items: Me["role"][] }>("/auth/dev-roles"),
  devLogin: (role: Me["role"]) => request<Me>(`/auth/dev-login/${role}`, { method: "POST" }),
  me: () => request<Me>("/auth/me"),
  users: () => request<{ items: Me[] }>("/auth/users"),
  setRole: (userId: number, role: Me["role"]) =>
    request<Me>(`/auth/users/${userId}/role`, { method: "POST", body: JSON.stringify({ role }) }),
  myInquiries: () => request<{ items: MyInquiry[] }>("/me/inquiries"),
  setVisibility: (publicId: string, visibility: "public" | "private") =>
    request<{ public_id: string; visibility: string }>(`/inquiries/${encodeURIComponent(publicId)}/visibility`, {
      method: "POST",
      body: JSON.stringify({ visibility }),
    }),
  board: () => request<{ items: BoardItem[] }>("/board"),
  boardDetail: (publicId: string) => request<BoardDetail>(`/board/${encodeURIComponent(publicId)}`),
  hide: (publicId: string) => request<{ visibility: string }>(`/team/inquiries/${encodeURIComponent(publicId)}/hide`, { method: "POST" }),
  consoleList: () => request<{ items: ConsoleItem[] }>("/console/inquiries"),
  consoleDetail: (publicId: string) => request<ConsoleDetail>(`/console/inquiries/${encodeURIComponent(publicId)}`),
  consoleResolve: (publicId: string) =>
    request<ConsoleDetail>(`/console/inquiries/${encodeURIComponent(publicId)}/resolve`, { method: "POST" }),
  notifications: () => request<{ open_escalations: number; items: Notification[] }>("/console/notifications"),
  getInquiry: (publicId: string) => request<InquiryView>(`/inquiries/${encodeURIComponent(publicId)}`),
  escalate: (publicId: string) => request<InquiryView>(`/inquiries/${encodeURIComponent(publicId)}/escalate`, { method: "POST" }),
  feedback: (publicId: string, helpful: boolean) =>
    request<InquiryView>(`/inquiries/${encodeURIComponent(publicId)}/feedback`, { method: "POST", body: JSON.stringify({ helpful }) }),
};
