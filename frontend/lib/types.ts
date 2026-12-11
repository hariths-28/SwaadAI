// TypeScript mirror of backend/app/contracts.py and the view shapes in PRD §9.4.
// Field names are identical to the backend.

export type AgentName = "ops" | "call";
export type RunStatus = "RUNNING" | "WAITING" | "DONE" | "FAILED";
export type WaitingFor = "call" | "family" | "cook" | null;

export interface AgentRunView {
  id: number;
  agent: AgentName;
  parent_run_id: number | null;
  status: RunStatus;
  waiting_for: WaitingFor;
  steps: number;
  summary: string | null;
  started_at: string;
  ended_at: string | null;
  llm_calls: number;
  tokens: number;
  error?: string | null;
}

export type TraceKind =
  | "start" | "thought" | "tool_call" | "tool_result" | "blocked" | "wait"
  | "resume" | "say" | "heard" | "handoff" | "fallback" | "error" | "done";

export interface TraceEventView {
  id: number;
  run_id: number;
  agent: AgentName;
  kind: TraceKind;
  name: string | null;
  detail: Record<string, unknown>;
  duration_ms: number | null;
  created_at: string;
}

export interface Dish {
  id: string;
  name_en: string;
  name_hi: string;
  course: "main" | "side" | "staple";
  tags: string[];
}

export interface Menu {
  index: 1 | 2 | 3;
  main: Dish;
  side: Dish;
  staple: Dish;
  score: number;
  why: string[];
  uses_items: string[];
}

export interface OrderLine {
  item_id: string;
  sku: string;
  name_en: string;
  qty_packs: number;
  price_inr: number;
  priority: "essential" | "normal" | "optional";
}

export interface TodayView {
  run: AgentRunView | null;
  call: { call_id: number; status: string } | null;
  chosen_menu: Menu | null;
  draft_or_order: {
    id: number;
    status: string;
    lines: OrderLine[];
    total_inr: number;
    decision_reason: string | null;
  } | null;
  escalation: { id: number; kind: string; message: string; status: string } | null;
  notifications: { id: number; message: string; kind: "info" | "warning"; created_at: string }[];
  budget: { status: string | null; amount_inr: number; spent_inr: number; remaining_inr: number } | null;
  summary: string | null;
}

export interface OrderView {
  id: number;
  status: string;
  lines: OrderLine[];
  total_inr: number;
  decision_reason: string | null;
  shop_order_id: string | null;
  waybill: string | null;
  created_at: string;
}

export interface PantryItem {
  item_id: string;
  name_en: string;
  name_hi: string;
  qty: number;
  unit: string;
  daily_use: number;
  confidence: number;
  last_confirmed: string;
  days_left: number;
}

export type CallStatus = "SCHEDULED" | "RINGING" | "IN_PROGRESS" | "ENDED" | "MISSED";

export interface CurrentCall {
  call_id: number;
  status: CallStatus;
  cook_name: string | null;
  salutation: string;
  /** 1 = first call today, 2 = the retry. MISSED with attempt === max_attempts means no more calls today. */
  attempt?: number;
  max_attempts?: number;
}

export type CallPhase = "greeting" | "stock" | "clarify" | "menus" | "closing" | "ended";

export interface TurnResponse {
  call_id: number;
  transcript: string | null;
  reply_text: string;
  reply_audio_url: string | null;
  menus: Menu[] | null;
  chosen_menu_index: number | null;
  phase: CallPhase;
  done: boolean;
}

export interface CallView {
  id: number;
  status: CallStatus;
  turns: { speaker: "agent" | "cook"; text: string; created_at: string }[];
  menus: Menu[] | null;
  chosen_menu_index: number | null;
}

export interface Household {
  id: number;
  name: string;
  cook_name: string;
  cook_phone: string;
  cook_salutation: string;
  call_time: string;
  pincode: string;
  auto_limit_inr: number;
  weekly_budget_inr: number;
  language: string;
}

export interface HouseholdMember {
  id: number;
  household_id?: number | null;
  name: string;
  age: number;
  likes: string[];
  dislikes: string[];
}

export type RuleType = "exclude_tag" | "exclude_ingredient" | "weekday_exclude_tag";

export interface HouseholdRule {
  id?: number | null;
  household_id?: number | null;
  member_id: number | null;
  type: RuleType;
  value: string;
  weekday?: number | null;
  dates?: string[] | null;
  note: string;
  active: boolean;
}

export interface Settings {
  household: Household;
  members: HouseholdMember[];
  rules: HouseholdRule[];
}

export interface RuleProposal {
  id: number;
  member_name: string | null;
  type: string;
  value: string;
  weekday?: number | null;
  reason: string;
  status: "PENDING" | "ACCEPTED" | "REJECTED";
}

export interface EvalReport {
  eval_id: number;
  created_at: string;
  model: string;
  repeats: number;
  totals: {
    runs: number;
    passed: number;
    pass_rate: number;
    avg_steps: number;
    avg_llm_calls: number;
    avg_seconds: number;
    rule_violations: number;
    unapproved_over_limit_orders: number;
  };
  scenarios: {
    id: string;
    title: string;
    runs: number;
    passed: number;
    failures: { run: number; assertion: string; detail: string }[];
  }[];
}

export interface ScenarioInfo {
  id: string;
  title: string;
  description?: string;
}

export interface DemoFlags {
  pincode_ok: boolean;
  out_of_stock: string[];
  rider_available: boolean;
  today?: string;
}
