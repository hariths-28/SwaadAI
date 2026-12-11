import type { AgentRunView, TraceEventView } from "./types";

/** Merge newly polled events into the list. Ordered by id, duplicates dropped. */
export function mergeEvents(prev: TraceEventView[], incoming: TraceEventView[]): TraceEventView[] {
  if (incoming.length === 0) return prev;
  const seen = new Set(prev.map((e) => e.id));
  const fresh = incoming.filter((e) => !seen.has(e.id));
  if (fresh.length === 0) return prev;
  return [...prev, ...fresh].sort((a, b) => a.id - b.id);
}

export type AgentFilter = "all" | "ops" | "call";

export function filterEvents(events: TraceEventView[], filter: AgentFilter): TraceEventView[] {
  return filter === "all" ? events : events.filter((e) => e.agent === filter);
}

export interface RunStatusLabel {
  label: string;
  tone: "running" | "waiting" | "done" | "failed" | "idle";
}

export function runStatusLabel(run: AgentRunView | null): RunStatusLabel {
  if (!run) return { label: "Idle", tone: "idle" };
  switch (run.status) {
    case "RUNNING":
      return { label: "Running", tone: "running" };
    case "WAITING":
      if (run.waiting_for === "family") return { label: "Waiting for family", tone: "waiting" };
      return { label: "Waiting for cook", tone: "waiting" };
    case "DONE":
      return { label: "Done", tone: "done" };
    case "FAILED":
      return { label: "Failed", tone: "failed" };
  }
}

export function detailText(event: TraceEventView, key = "text"): string {
  const value = event.detail[key];
  return typeof value === "string" ? value : "";
}

/** One-line summary of a tool's JSON args, e.g. `pantry, rules`. */
export function summarizeArgs(args: unknown): string {
  if (!args || typeof args !== "object") return "";
  const entries = Object.entries(args as Record<string, unknown>);
  if (entries.length === 0) return "";
  return entries
    .map(([k, v]) => `${k}=${typeof v === "string" ? v : JSON.stringify(v)}`)
    .join(", ");
}

/** Short one-liner for a tool_result's JSON (PRD §19.3: "draft #5: 2 items, ₹420"). */
export function summarizeResult(detail: Record<string, unknown>): string {
  if (typeof detail.summary === "string") return detail.summary;
  if (detail.ok === false) {
    const why = detail.error ?? detail.reason ?? detail.reason_code;
    return `failed${typeof why === "string" ? `: ${why}` : ""}`;
  }
  const parts: string[] = [];
  for (const [key, value] of Object.entries(detail)) {
    if (key === "ok") continue;
    if (Array.isArray(value)) parts.push(`${key}: ${value.length}`);
    else if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") parts.push(`${key}: ${value}`);
    if (parts.length === 3) break;
  }
  return parts.join(" · ") || "ok";
}

export interface ConfidenceUpdate {
  item_id: string;
  name_hi?: string;
  qty?: number | null;
  unit?: string | null;
  confidence: number;
}

/** record_stock results carry per-item confidence; the design shows a bar for each. */
export function confidenceUpdates(event: TraceEventView): ConfidenceUpdate[] {
  if (event.kind !== "tool_result" || event.name !== "record_stock") return [];
  const updated = event.detail.updated;
  if (!Array.isArray(updated)) return [];
  return updated.filter(
    (u): u is ConfidenceUpdate => typeof u === "object" && u !== null && typeof (u as ConfidenceUpdate).confidence === "number",
  );
}

export function agentLabel(agent: "ops" | "call"): string {
  return agent === "ops" ? "Ops" : "Call";
}

/** Items the Ops agent asked the Call agent to focus on, for the handoff card. */
export function handoffFocus(event: TraceEventView): string[] {
  const hi = event.detail.focus_hi;
  const ids = event.detail.focus_item_ids;
  const pick = Array.isArray(hi) && hi.length ? hi : Array.isArray(ids) ? ids : [];
  return pick.filter((x): x is string => typeof x === "string");
}

export function waitLabel(waitingFor: unknown): string {
  if (waitingFor === "family") return "waiting for family approval";
  if (waitingFor === "cook") return "waiting for the cook";
  return "waiting for the call";
}
