/**
 * Offline stand-in for the backend (NEXT_PUBLIC_USE_MOCK=true).
 * Plays the PRD "E2" story: cook call → over-limit order → family approval → placed.
 * State lives in module memory; events are appended by timers so the screens
 * exercise the same polling code paths as the real API.
 */
import type { Api, HoldStatus } from "./api";
import { formatInr } from "./format";
import type {
  AgentRunView, CallView, DemoFlags, Dish, EvalReport, Menu, OrderLine, OrderView, PantryItem,
  RuleProposal, Settings, TodayView, TraceEventView, TurnResponse,
} from "./types";

const dish = (id: string, en: string, hi: string, course: Dish["course"], tags: string[] = []): Dish => ({
  id, name_en: en, name_hi: hi, course, tags,
});

const MENUS: Menu[] = [
  { index: 1, main: dish("dal_tadka", "Dal tadka", "दाल तड़का", "main"), side: dish("aloo_gobi", "Aloo gobi", "आलू गोभी", "side"), staple: dish("roti", "Roti", "रोटी", "staple"), score: 0.9, why: ["गोभी बची है"], uses_items: ["toor_dal", "gobi"] },
  { index: 2, main: dish("rajma", "Rajma chawal", "राजमा चावल", "main"), side: dish("salad", "Salad", "सलाद", "side"), staple: dish("rice", "Rice", "चावल", "staple"), score: 0.7, why: ["राजमा रात भर भिगोया"], uses_items: ["rajma"] },
  { index: 3, main: dish("paneer_bhurji", "Paneer bhurji", "पनीर भुर्जी", "main"), side: dish("raita", "Raita", "रायता", "side"), staple: dish("roti", "Roti", "रोटी", "staple"), score: 0.6, why: ["पनीर मंगाना पड़ेगा"], uses_items: ["paneer"] },
];

const LINES: OrderLine[] = [
  { item_id: "paneer", sku: "PAN-400", name_en: "Paneer 400 g", qty_packs: 1, price_inr: 180, priority: "essential" },
  { item_id: "oil", sku: "OIL-1L", name_en: "Oil 1 L", qty_packs: 1, price_inr: 190, priority: "essential" },
  { item_id: "atta", sku: "ATA-5K", name_en: "Atta 5 kg", qty_packs: 1, price_inr: 710, priority: "normal" },
];
const TOTAL = LINES.reduce((s, l) => s + l.price_inr, 0);

const settings: Settings = {
  household: {
    id: 1, name: "Ojal Sharma", cook_name: "Sunita", cook_phone: "+919800000000", cook_salutation: "Sunita ji",
    call_time: "07:00", pincode: "632014", auto_limit_inr: 800, weekly_budget_inr: 4000, language: "hi",
  },
  members: [
    { id: 1, name: "Dadaji", age: 74, likes: ["dal"], dislikes: [] },
    { id: 2, name: "Mummy", age: 46, likes: [], dislikes: [] },
    { id: 3, name: "Riya", age: 9, likes: ["paneer"], dislikes: ["karela"] },
  ],
  rules: [
    { id: 1, member_id: 1, type: "exclude_tag", value: "added_sugar", note: "Diabetic", active: true },
    { id: 2, member_id: 2, type: "exclude_tag", value: "high_salt", note: "Low salt", active: true },
    { id: 3, member_id: 3, type: "exclude_tag", value: "spicy", note: "No spicy", active: true },
    { id: 4, member_id: null, type: "weekday_exclude_tag", value: "non_veg", weekday: 1, note: "Tuesdays", active: true },
  ],
};

let pantry: PantryItem[] = [
  ["atta", "Atta", "आटा", 1.2, "kg", 0.5, 0.6, "2026-12-06"],
  ["toor_dal", "Toor dal", "तूर दाल", 0.15, "kg", 0.15, 0.9, "2026-12-08"],
  ["paneer", "Paneer", "पनीर", 0.15, "kg", 0.15, 0.42, "2026-12-04"],
  ["oil", "Oil", "तेल", 0.1, "L", 0.07, 0.9, "2026-12-08"],
  ["rice", "Rice", "चावल", 3, "kg", 0.25, 0.9, "2026-12-07"],
  ["onion", "Onion", "प्याज़", 1.5, "kg", 0.3, 0.8, "2026-12-08"],
  ["gobi", "Cauliflower", "गोभी", 0.6, "kg", 0.3, 0.7, "2026-12-09"],
  ["salt", "Salt", "नमक", 0.9, "kg", 0.02, 0.9, "2026-12-01"],
].map(([item_id, name_en, name_hi, qty, unit, daily_use, confidence, last_confirmed]) => ({
  item_id: item_id as string, name_en: name_en as string, name_hi: name_hi as string,
  qty: qty as number, unit: unit as string, daily_use: daily_use as number,
  confidence: confidence as number, last_confirmed: last_confirmed as string,
  days_left: Math.round(((qty as number) / (daily_use as number)) * 10) / 10,
}));

const PAST_ORDERS: OrderView[] = [
  { id: 3, status: "DELIVERED", lines: LINES.slice(0, 2), total_inr: 370, decision_reason: "Under your ₹800 limit — placed automatically.", shop_order_id: "SHOP-1003", waybill: "DLV-5521", created_at: "2026-12-05T07:12:00Z" },
  { id: 2, status: "PLACED", lines: LINES.slice(1), total_inr: 900, decision_reason: "Approved by family.", shop_order_id: "SHOP-1002", waybill: "DLV-5514", created_at: "2026-12-02T07:20:00Z" },
];

const proposals: RuleProposal[] = [
  { id: 1, member_name: null, type: "exclude_ingredient", value: "paneer", reason: "You said “is hafte paneer mat lena” while rejecting the order.", status: "PENDING" },
];

let flags: DemoFlags = { pincode_ok: true, out_of_stock: [], rider_available: true };

// ---------------------------------------------------------------- live state
interface Live {
  runId: number;
  startedAt: number;
  endedAt: number | null;
  status: AgentRunView["status"];
  waitingFor: AgentRunView["waiting_for"];
  steps: number;
  llmCalls: number;
  events: TraceEventView[];
  callStatus: "NONE" | "RINGING" | "IN_PROGRESS" | "ENDED" | "MISSED";
  turns: CallView["turns"];
  menusOffered: boolean;
  chosen: number | null;
  escalation: { id: number; status: "PENDING" | "APPROVED" | "REJECTED" } | null;
  order: { status: string } | null;
  summary: string | null;
}

let live: Live | null = null;
let nextRunId = 100;
let nextEventId = 1;
let timers: ReturnType<typeof setTimeout>[] = [];
let hold: HoldStatus = { status: "AUTHORIZED", amount_inr: 4000, spent_inr: 2480, remaining_inr: 1520 };

const nowIso = () => new Date().toISOString();

function emit(kind: TraceEventView["kind"], agent: "ops" | "call", name: string | null, detail: Record<string, unknown> = {}) {
  if (!live) return;
  live.events.push({
    id: nextEventId++, run_id: live.runId, agent, kind, name, detail,
    duration_ms: kind === "tool_result" ? 120 + Math.round(Math.random() * 400) : null, created_at: nowIso(),
  });
  if (kind === "tool_call") live.steps += 1;
  if (kind === "thought") live.llmCalls += 1;
}

function later(ms: number, fn: () => void) {
  timers.push(setTimeout(() => live && fn(), ms));
}

function clearTimers() {
  timers.forEach(clearTimeout);
  timers = [];
}

function startOpsScript() {
  emit("start", "ops", null, { agent: "ops", goal: "Plan today's meals and groceries" });
  later(900, () => emit("thought", "ops", null, { text: "Paneer bought 5 days ago, estimate is weak. Ask the cook." }));
  later(1800, () => emit("tool_call", "ops", "get_pantry_status", { args: { only_low: true } }));
  later(2400, () => emit("tool_result", "ops", "get_pantry_status", { ok: true, items: 3 }));
  later(3200, () => emit("tool_call", "ops", "start_cook_call", { args: { focus_item_ids: ["atta", "toor_dal", "paneer"] } }));
  later(3500, () => {
    emit("handoff", "ops", "start_cook_call", { call_id: 7, focus_item_ids: ["atta", "toor_dal", "paneer"], focus_hi: ["आटा", "दाल", "पनीर"] });
    emit("wait", "ops", "start_cook_call", { waiting_for: "call" });
    if (!live) return;
    live.status = "WAITING";
    live.waitingFor = "call";
    live.callStatus = "RINGING";
  });
}

function finishCallScript() {
  if (!live) return;
  live.callStatus = "ENDED";
  emit("say", "call", "end_call", { text: "ठीक है दीदी, धन्यवाद!", call_id: 7 });
  later(600, () => {
    if (!live) return;
    live.status = "RUNNING";
    live.waitingFor = null;
    emit("resume", "ops", null, { call_summary: "chosen menu 1", status: "COMPLETED" });
  });
  later(1400, () => emit("tool_call", "ops", "build_reorder", { args: { horizon_days: 7 } }));
  later(1900, () => emit("tool_result", "ops", "build_reorder", { ok: true, draft_id: 5, total_inr: TOTAL, summary: `draft #5: 3 items, ${formatInr(TOTAL)}` }));
  later(2600, () => emit("tool_call", "ops", "place_order", { args: { draft_id: 5 } }));
  later(3000, () => emit("blocked", "ops", "place_order", { reason_code: "OVER_LIMIT", reason: `${formatInr(TOTAL)} is above your ₹800 limit` }));
  later(3800, () => {
    emit("tool_call", "ops", "request_family_approval", { args: { draft_id: 5 } });
    emit("wait", "ops", "request_family_approval", { waiting_for: "family" });
    if (!live) return;
    live.status = "WAITING";
    live.waitingFor = "family";
    live.escalation = { id: 9, status: "PENDING" };
  });
}

function finishOps(approved: boolean) {
  if (!live) return;
  live.status = "RUNNING";
  live.waitingFor = null;
  emit("resume", "ops", null, { approved, comment: null });
  if (approved) {
    later(900, () => emit("tool_call", "ops", "place_order", { args: { draft_id: 5 } }));
    later(1500, () => {
      emit("tool_result", "ops", "place_order", { ok: true, status: "PLACED", total_inr: TOTAL });
      if (live) {
        live.order = { status: "PLACED" };
        hold = { ...hold, spent_inr: hold.spent_inr + TOTAL, remaining_inr: hold.remaining_inr - TOTAL };
      }
    });
  }
  later(approved ? 2300 : 900, () => {
    if (!live) return;
    live.summary = approved
      ? `Menu: Dal tadka + Aloo gobi + Roti. Ordered paneer, oil and atta (${formatInr(TOTAL)}) after family approval.`
      : "Menu: Dal tadka + Aloo gobi + Roti. Family declined the grocery order; nothing was bought.";
    live.status = "DONE";
    live.endedAt = Date.now();
    emit("done", "ops", "finish", { summary_en: live.summary });
  });
}

// ---------------------------------------------------------------- views
function runView(l: Live): AgentRunView {
  return {
    id: l.runId, agent: "ops", parent_run_id: null, status: l.status, waiting_for: l.waitingFor,
    steps: l.steps, summary: l.summary, started_at: new Date(l.startedAt).toISOString(),
    ended_at: l.endedAt ? new Date(l.endedAt).toISOString() : null, llm_calls: l.llmCalls, tokens: l.llmCalls * 900,
  };
}

function todayView(): TodayView {
  const l = live;
  const chosen = l?.chosen ? MENUS.find((m) => m.index === l.chosen) ?? null : null;
  return {
    run: l ? runView(l) : null,
    call: l && l.callStatus !== "NONE" ? { call_id: 7, status: l.callStatus } : null,
    chosen_menu: chosen,
    draft_or_order: l && l.events.some((e) => e.name === "build_reorder" && e.kind === "tool_result")
      ? { id: 5, status: l.order?.status ?? "DRAFT", lines: LINES, total_inr: TOTAL, decision_reason: l.order ? "Approved by family." : `Over your ₹800 limit — needs approval.` }
      : null,
    escalation: l?.escalation
      ? { id: l.escalation.id, kind: "OVER_LIMIT", status: l.escalation.status, message: `Approve ${formatInr(TOTAL)} order?\nPaneer and oil are both low · over your ₹800 limit` }
      : null,
    notifications: [],
    budget: { ...hold },
    summary: l?.summary ?? null,
  };
}

const delay = <T>(value: T): Promise<T> => Promise.resolve(value);

const turnResponse = (text: string | null, reply: string, extra: Partial<TurnResponse> = {}): TurnResponse => ({
  call_id: 7, transcript: text, reply_text: reply, reply_audio_url: null, menus: null,
  chosen_menu_index: null, phase: "stock", done: false, ...extra,
});

export const mockApi: Api = {
  today: () => delay(todayView()),
  pantry: () => delay(structuredClone(pantry)),
  updatePantry: (id, patch) => {
    pantry = pantry.map((p) => {
      if (p.item_id !== id) return p;
      const qty = patch.qty ?? p.qty;
      const daily_use = patch.daily_use ?? p.daily_use;
      return { ...p, qty, daily_use, confidence: 1, days_left: daily_use > 0 ? Math.round((qty / daily_use) * 10) / 10 : 99 };
    });
    return delay(pantry.find((p) => p.item_id === id)!);
  },
  orders: () => {
    const placed: OrderView[] = live?.order
      ? [{ id: 5, status: "PLACED", lines: LINES, total_inr: TOTAL, decision_reason: "Approved by family.", shop_order_id: "SHOP-1005", waybill: "DLV-5530", created_at: nowIso() }]
      : [];
    return delay([...placed, ...PAST_ORDERS]);
  },
  settings: () => delay(structuredClone(settings)),
  saveSettings: (s) => {
    Object.assign(settings, structuredClone(s));
    return delay(structuredClone(settings));
  },
  ruleProposals: () => delay(structuredClone(proposals)),
  resolveRuleProposal: (id, accept) => {
    const p = proposals.find((x) => x.id === id)!;
    p.status = accept ? "ACCEPTED" : "REJECTED";
    return delay({ ...p });
  },
  hold: () => delay({ ...hold }),

  latestRun: () => delay(live ? runView(live) : null),
  trace: (root, after) => delay(live && live.runId === root ? live.events.filter((e) => e.id > after) : []),
  runMorning: () => {
    clearTimers();
    live = {
      runId: nextRunId++, startedAt: Date.now(), endedAt: null, status: "RUNNING", waitingFor: null, steps: 0, llmCalls: 0,
      events: [], callStatus: "NONE", turns: [], menusOffered: false, chosen: null, escalation: null, order: null, summary: null,
    };
    startOpsScript();
    return delay({ run_id: live.runId });
  },
  resetDemo: () => {
    clearTimers();
    live = null;
    hold = { status: "AUTHORIZED", amount_inr: 4000, spent_inr: 2480, remaining_inr: 1520 };
    return delay({ ok: true });
  },
  approve: () => {
    if (live?.escalation) live.escalation.status = "APPROVED";
    finishOps(true);
    return delay({ ok: true });
  },
  reject: () => {
    if (live?.escalation) live.escalation.status = "REJECTED";
    finishOps(false);
    return delay({ ok: true });
  },

  currentCall: () =>
    delay(live && live.callStatus !== "NONE" ? { call_id: 7, status: live.callStatus, cook_name: "Sunita", salutation: "Sunita ji" } : null),
  callView: () => delay({
    id: 7,
    status: !live || live.callStatus === "NONE" ? "ENDED" : live.callStatus,
    turns: live?.turns ?? [],
    menus: live?.menusOffered ? MENUS : null,
    chosen_menu_index: live?.chosen ?? null,
  }),
  answerCall: () => {
    if (live) {
      live.callStatus = "IN_PROGRESS";
      const text = "नमस्ते सुनीता जी, आज के खाने के लिए आटा, दाल और पनीर कितना बचा है?";
      live.turns.push({ speaker: "agent", text, created_at: nowIso() });
      emit("say", "call", "say", { text, call_id: 7 });
      return delay(turnResponse(null, text, { phase: "greeting" }));
    }
    return delay(turnResponse(null, "", { phase: "ended", done: true }));
  },
  declineCall: () => {
    if (live) live.callStatus = "MISSED";
    return delay({ ok: true });
  },
  sendTurn: (_id, text) => {
    if (!live) return delay(turnResponse(text, "", { phase: "ended", done: true }));
    live.turns.push({ speaker: "cook", text, created_at: nowIso() });
    emit("heard", "call", null, { text, call_id: 7 });
    if (!live.menusOffered) {
      live.menusOffered = true;
      const reply = "नमस्ते सुनीता जी, आज के खाने के लिए तीन विकल्प हैं:";
      live.turns.push({ speaker: "agent", text: reply, created_at: nowIso() });
      emit("say", "call", "say", { text: reply, call_id: 7 });
      return delay(turnResponse(text, reply, { phase: "menus", menus: MENUS }));
    }
    const picked = /दूसरा|doosra|2/i.test(text) ? 2 : /तीसरा|teesra|3/i.test(text) ? 3 : 1;
    live.chosen = picked;
    const reply = "ठीक है दीदी, धन्यवाद!";
    live.turns.push({ speaker: "agent", text: reply, created_at: nowIso() });
    finishCallScript();
    return delay(turnResponse(text, reply, { phase: "ended", done: true, menus: MENUS, chosen_menu_index: picked }));
  },

  runEvals: () => delay({ eval_id: 1 }),
  latestEvals: () => delay<EvalReport>({
    eval_id: 1, created_at: nowIso(), model: "mock", repeats: 3,
    totals: { runs: 39, passed: 36, pass_rate: 0.923, avg_steps: 9, avg_llm_calls: 11, avg_seconds: 21, rule_violations: 0, unapproved_over_limit_orders: 0 },
    scenarios: [
      { id: "E1", title: "Happy path, auto order", runs: 3, passed: 3, failures: [] },
      { id: "E2", title: "Over limit, approved", runs: 3, passed: 3, failures: [] },
      { id: "E5", title: "Out of stock", runs: 3, passed: 2, failures: [{ run: 2, assertion: "tool_called find_substitute", detail: "agent skipped the substitute step" }] },
    ],
  }),
  scenarios: () => delay([
    { id: "E1", title: "Happy path, auto order" },
    { id: "E2", title: "Over limit, approved" },
    { id: "E5", title: "Out of stock" },
  ]),
  flags: () => delay({ ...flags }),
  setFlags: (patch) => {
    flags = { ...flags, ...patch };
    return delay({ ...flags });
  },
};
