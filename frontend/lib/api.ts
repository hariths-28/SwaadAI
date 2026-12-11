import { mockApi } from "./mock";
import type {
  AgentRunView, CallView, CurrentCall, DemoFlags, EvalReport, OrderView, PantryItem,
  RuleProposal, ScenarioInfo, Settings, TodayView, TraceEventView, TurnResponse,
} from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

export function formatDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail.trim() || null;

  if (Array.isArray(detail)) {
    const messages = detail.map((item) => {
      if (typeof item === "string") return item;
      if (!item || typeof item !== "object") return null;

      const error = item as { loc?: unknown; msg?: unknown };
      if (typeof error.msg !== "string") return null;
      const location = Array.isArray(error.loc) ? error.loc.map(String).join(".") : "";
      return location ? `${location}: ${error.msg}` : error.msg;
    }).filter((message): message is string => message !== null);
    return messages.length ? messages.join("; ") : null;
  }

  if (detail && typeof detail === "object") {
    const error = detail as { error?: unknown; message?: unknown; reason?: unknown; reason_code?: unknown };
    if (typeof error.reason === "string") {
      return typeof error.reason_code === "string"
        ? `${error.reason} (${error.reason_code})`
        : error.reason;
    }
    if (typeof error.error === "string") return error.error;
    if (typeof error.message === "string") return error.message;
  }

  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: unknown };
      detail = formatDetail(body.detail) ?? detail;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail || `HTTP ${res.status}`);
  }
  return (await res.json()) as T;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export interface HoldStatus {
  status: string | null;
  amount_inr: number;
  spent_inr: number;
  remaining_inr: number;
}

/** Every call the UI makes. The mock implements the same interface. */
export interface Api {
  today(): Promise<TodayView>;
  pantry(): Promise<PantryItem[]>;
  updatePantry(itemId: string, patch: { qty?: number; daily_use?: number }): Promise<PantryItem>;
  orders(): Promise<OrderView[]>;
  settings(): Promise<Settings>;
  saveSettings(settings: Settings): Promise<Settings>;
  ruleProposals(): Promise<RuleProposal[]>;
  resolveRuleProposal(id: number, accept: boolean): Promise<RuleProposal>;
  hold(): Promise<HoldStatus>;

  latestRun(): Promise<AgentRunView | null>;
  trace(rootRunId: number, afterId: number): Promise<TraceEventView[]>;
  runMorning(scenarioId?: string): Promise<{ run_id: number }>;
  resetDemo(scenarioId?: string): Promise<{ ok: boolean }>;
  approve(escalationId: number, comment?: string): Promise<{ ok: boolean }>;
  reject(escalationId: number, comment?: string): Promise<{ ok: boolean }>;

  currentCall(): Promise<CurrentCall | null>;
  callView(callId: number): Promise<CallView>;
  answerCall(callId: number): Promise<TurnResponse>;
  declineCall(callId: number): Promise<{ ok: boolean }>;
  sendTurn(callId: number, text: string): Promise<TurnResponse>;

  runEvals(opts?: { scenario_ids?: string[]; repeats?: number }): Promise<{ eval_id: number }>;
  latestEvals(): Promise<EvalReport | null>;
  scenarios(): Promise<ScenarioInfo[]>;
  flags(): Promise<DemoFlags>;
  setFlags(patch: Partial<DemoFlags>): Promise<DemoFlags>;
}

const H = "/api/households/1";

const httpApi: Api = {
  today: () => request(`${H}/today`),
  pantry: () => request(`${H}/pantry`),
  updatePantry: (id, patch) =>
    request(`${H}/pantry/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(patch) }),
  orders: () => request(`${H}/orders`),
  settings: () => request(`${H}/settings`),
  saveSettings: (s) => request(`${H}/settings`, { method: "PUT", body: JSON.stringify(s) }),
  ruleProposals: () => request(`${H}/rule-proposals`),
  resolveRuleProposal: (id, accept) => post(`/api/rule-proposals/${id}/${accept ? "accept" : "reject"}`),
  hold: () => request("/api/payments/hold"),

  latestRun: () => request("/api/runs/latest"),
  trace: (rootRunId, afterId) => request(`/api/trace?root_run_id=${rootRunId}&after_id=${afterId}`),
  runMorning: (scenarioId) => post("/api/demo/run-morning", scenarioId ? { scenario_id: scenarioId } : {}),
  resetDemo: (scenarioId) => post("/api/demo/reset", scenarioId ? { scenario_id: scenarioId } : {}),
  approve: (id, comment) => post(`/api/escalations/${id}/approve`, comment ? { comment } : {}),
  reject: (id, comment) => post(`/api/escalations/${id}/reject`, comment ? { comment } : {}),

  currentCall: () => request("/api/call/current"),
  callView: (id) => request(`/api/call/${id}`),
  answerCall: (id) => post(`/api/call/${id}/answer`),
  declineCall: (id) => post(`/api/call/${id}/decline`),
  sendTurn: (id, text) => post(`/api/call/${id}/turn`, { text }),

  runEvals: (opts) => post("/api/evals/run", opts ?? {}),
  latestEvals: () => request("/api/evals/latest"),
  scenarios: () => request("/api/scenarios"),
  flags: () => request("/api/demo/flags"),
  setFlags: (patch) => post("/api/demo/flags", patch),
};

export const USE_MOCK = process.env.NEXT_PUBLIC_USE_MOCK === "true";
export const api: Api = USE_MOCK ? mockApi : httpApi;
