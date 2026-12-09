// TypeScript mirror of backend/app/contracts.py and PRD Section 9.3.
// Owner: Person 4, agreed with all. Change only together with contracts.py.

export type Unit = "kg" | "g" | "l" | "ml" | "pcs" | "pack";
export type Level = "empty" | "low" | "half" | "enough" | "full";

export interface StockReport {
  item_id: string;
  qty: number | null;
  unit: Unit | null;
  level: Level | null;
  confidence: number;
  raw_text: string;
}

export interface PantryItem {
  item_id: string;
  name_en: string;
  name_hi: string;
  qty: number;
  unit: Unit;
  daily_use: number;
  confidence: number;
  last_confirmed: string; // ISO date
  days_left: number;
}

export interface Dish {
  id: string;
  name_en: string;
  name_hi: string;
  course: "main" | "side" | "staple";
  ingredients: Record<string, number>;
  tags: string[];
}

export interface Menu {
  index: number; // 1, 2 or 3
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
  qty_packs: number;
  price_inr: number;
}

export type ReasonCode =
  | "OK" | "OVER_LIMIT" | "LOW_CONFIDENCE" | "NOT_IN_CATALOG"
  | "PINCODE" | "NO_HOLD" | "OVER_BUDGET" | "NOTHING_NEEDED";

export interface Decision {
  action: "auto" | "ask_family" | "none";
  lines: OrderLine[];
  total_inr: number;
  reason_code: ReasonCode;
  reason_text: string;
}

export type CallState =
  | "S0" | "S1" | "S2" | "S3" | "S4" | "S5" | "S6" | "S7" | "S8" | "S9a" | "S9b" | "S10"
  | "U1" | "U2" | "U3" | "U4" | "U5" | "U6" | "U7";

export interface TurnResponse {
  call_id: number;
  state: CallState;
  transcript: string | null;      // what the cook said (null on answer)
  reply_text: string;             // Hindi text the agent says
  reply_audio_url: string | null; // null => use browser speechSynthesis
  menus: Menu[] | null;           // present in S5/S6
  done: boolean;                  // true after S7
}

export interface CallTurn {
  seq: number;
  speaker: "agent" | "cook";
  text: string;
  audio_url: string | null;
  state: string;
  created_at: string;
}

export interface CallDetail {
  id: number;
  state: CallState;
  turns: CallTurn[];
  menus: Menu[];
  chosen_menu: number | null;
}

export interface TraceEvent {
  seq: number;
  time: string;
  state: string;
  step: string;
  detail: string;
}

export type OrderStatus =
  | "PENDING_APPROVAL" | "APPROVED" | "REJECTED" | "PLACED"
  | "SHIPPED" | "DELIVERED" | "FAILED" | "EXPIRED";

export interface Order {
  id: number;
  household_id: number;
  call_id: number | null;
  status: OrderStatus;
  lines_json: OrderLine[];
  total_inr: number;
  decision_reason: string;
  shop_order_id: string | null;
  waybill: string | null;
  created_at: string;
}

export interface Escalation {
  id: number;
  order_id: number | null;
  kind: "APPROVE_ORDER" | "COOK_UNREACHABLE" | "PINCODE" | "PAYMENT" | "NO_RIDER";
  message: string;
  status: "OPEN" | "APPROVED" | "REJECTED" | "EXPIRED";
  reminders_sent: number;
  created_at: string;
}

export interface Household {
  id: number;
  name: string;
  cook_name: string;
  cook_phone: string;
  cook_salutation: "didi" | "bhaiya";
  call_time: string;
  pincode: string;
  auto_limit_inr: number;
  weekly_budget_inr: number;
  language: string;
}

export interface Member {
  id: number;
  name: string;
  age: number;
  likes: string[];
  dislikes: string[];
}

export interface Rule {
  id: number;
  member_id: number | null; // null = whole family
  type: "exclude_tag" | "exclude_ingredient" | "weekday_exclude_tag" | "fasting_dates";
  value: string;
  weekday: number | null;   // 0 = Monday … 6 = Sunday
  dates: string[] | null;
  note: string;
}

export interface Settings {
  household: Household;
  members: Member[];
  rules: Rule[];
}

export interface Today {
  call_status: string;
  chosen_menu: Menu | null;
  order: Order | null;
  escalation: Escalation | null;
}

export interface HoldStatus {
  status: string;
  amount_inr: number;
  spent_inr: number;
  remaining_inr: number;
}

export interface DailyPoint {
  day: number;
  stockouts: number;
  spend_inr: number;
  alerts: number;
}

export interface StrategyResult {
  stockout_days: number;
  waste_kg: number;
  spend_inr: number;
  family_alerts: number;
  rule_violations: number;
  avg_questions_per_call: number;
  daily: DailyPoint[];
}

export interface SimResult {
  days: number;
  seed: number;
  swaad: StrategyResult;
  baseline: StrategyResult;
}
