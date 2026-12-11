const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

/** ₹1,080 */
export function formatInr(value: number): string {
  return `₹${inr.format(Math.round(value))}`;
}

/** 83 → "01:23" */
export function formatClock(totalSeconds: number): string {
  const s = Math.max(0, Math.floor(totalSeconds));
  const mm = String(Math.floor(s / 60)).padStart(2, "0");
  const ss = String(s % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

export function elapsedSeconds(startIso: string, endIso: string | null, nowMs: number): number {
  const start = Date.parse(startIso);
  if (Number.isNaN(start)) return 0;
  const end = endIso ? Date.parse(endIso) : nowMs;
  return Math.max(0, (end - start) / 1000);
}

/** "Wed, 9 Dec" */
export function formatShortDate(date: Date): string {
  return date.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" });
}

/** "2026-12-08" → "8 Dec" (falls back to the raw text). */
export function formatDay(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

/** 0–100, safe against 0 / negative denominators. */
export function percent(part: number, whole: number): number {
  if (!(whole > 0)) return 0;
  return Math.min(100, Math.max(0, (part / whole) * 100));
}

export function initials(name: string): string {
  const letters = name.trim().split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]!.toUpperCase());
  return letters.join("") || "S";
}

/** "needs_review" → "Needs review" */
export function humanize(code: string): string {
  const text = code.replace(/_/g, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export type StockLevel = "ok" | "low" | "out";

/** PRD §19.6: green ≥ 4 days, amber 2–4, red < 2. */
export function stockLevel(daysLeft: number): StockLevel {
  if (daysLeft >= 4) return "ok";
  if (daysLeft >= 2) return "low";
  return "out";
}

/** 0.04999999999999999 -> "0.05", 2 -> "2", 0.125 -> "0.13". */
export function formatQty(value: number): string {
  return String(Math.round(value * 100) / 100);
}

export function formatDaysLeft(daysLeft: number): string {
  if (daysLeft >= 90) return "—";
  if (daysLeft < 0.5) return "<1 day";
  return `${Math.round(daysLeft * 10) / 10} d`;
}
