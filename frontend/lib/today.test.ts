import { describe, expect, it } from "vitest";
import { formatQty } from "./format";
import { isAwaitingFamily, loopSteps } from "./today";
import type { TodayView } from "./types";

const base = { run: null, call: null, chosen_menu: null, draft_or_order: null, escalation: null,
  notifications: [], budget: null, summary: null } as unknown as TodayView;

describe("Today screen", () => {
  it("shows the approval card for the backend's OPEN status", () => {
    const today = { ...base, escalation: { id: 1, kind: "APPROVE_ORDER", message: "₹900?", status: "OPEN" } };
    expect(isAwaitingFamily(today)).toBe(true);
    expect(isAwaitingFamily({ ...today, escalation: { ...today.escalation, status: "APPROVED" } })).toBe(false);
  });

  it("only counts the cook as instructed when the call really ended", () => {
    const missed = { ...base, call: { call_id: 2, status: "MISSED" } };
    expect(loopSteps(missed)[2].done).toBe(false);
    expect(loopSteps({ ...base, call: { call_id: 1, status: "ENDED" } })[2].done).toBe(true);
  });
});

describe("formatQty", () => {
  it("hides floating-point noise", () => {
    expect(formatQty(0.04999999999999999)).toBe("0.05");
    expect(formatQty(2)).toBe("2");
  });
});
