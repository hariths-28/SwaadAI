import type { TodayView } from "./types";

export interface LoopStep {
  label: string;
  done: boolean;
}

/** The three-step "loop status" from the Today screen. */
export function loopSteps(today: TodayView | undefined): LoopStep[] {
  const orderStatus = today?.draft_or_order?.status;
  return [
    { label: "Meal confirmed", done: Boolean(today?.chosen_menu) },
    { label: "Groceries placed", done: orderStatus === "PLACED" || orderStatus === "DELIVERED" },
    // Only when the call really ended with the cook (a missed call instructs nobody).
    { label: "Cook instructed", done: today?.call?.status === "ENDED" },
  ];
}

export const ORDER_STAGES = ["Draft", "Waiting approval", "Placed", "Delivered"] as const;

/** Index into ORDER_STAGES for a backend order status, -1 if unknown/rejected. */
export function orderStageIndex(status: string | undefined, escalationOpen: boolean): number {
  switch (status) {
    case "DRAFT":
      return escalationOpen ? 1 : 0;
    case "PENDING_APPROVAL":
    case "WAITING_APPROVAL":
      return 1;
    case "PLACED":
      return 2;
    case "DELIVERED":
      return 3;
    default:
      return -1;
  }
}

/** The backend marks an unanswered approval request as OPEN (PRD 14.1). */
export function isAwaitingFamily(today: TodayView | undefined): boolean {
  return today?.escalation?.status === "OPEN";
}
