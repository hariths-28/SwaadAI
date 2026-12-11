import type { Household, HouseholdMember, HouseholdRule, RuleType } from "./types";

export type FieldErrors = Partial<Record<keyof Household, string>>;

/** Mirrors the backend's HouseholdSettings validation so errors show before saving. */
export function validateHousehold(h: Household): FieldErrors {
  const errors: FieldErrors = {};
  if (!h.name.trim()) errors.name = "Required";
  if (!h.cook_name.trim()) errors.cook_name = "Required";
  if (!h.cook_salutation.trim()) errors.cook_salutation = "Required";
  if (!/^\d{2}:\d{2}$/.test(h.call_time)) errors.call_time = "Use HH:MM";
  if (!/^\d{6}$/.test(h.pincode)) errors.pincode = "6 digits";
  if (!(h.auto_limit_inr > 0)) errors.auto_limit_inr = "Must be above 0";
  if (!(h.weekly_budget_inr > 0)) errors.weekly_budget_inr = "Must be above 0";
  else if (h.auto_limit_inr > h.weekly_budget_inr) errors.auto_limit_inr = "Can’t exceed weekly budget";
  return errors;
}

export const RULE_TYPES: { value: RuleType; label: string }[] = [
  { value: "exclude_tag", label: "Avoid a food tag" },
  { value: "exclude_ingredient", label: "Avoid an ingredient" },
  { value: "weekday_exclude_tag", label: "Avoid a tag on a weekday" },
];

export const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function ruleLabel(rule: HouseholdRule): string {
  const note = rule.note?.trim();
  if (note) return note;
  const base = rule.value.replace(/_/g, " ");
  if (rule.type === "weekday_exclude_tag" && rule.weekday != null) return `${base} · ${WEEKDAYS[rule.weekday]?.slice(0, 3)}`;
  return base;
}

export function memberName(members: HouseholdMember[], memberId: number | null): string {
  if (memberId === null) return "Whole family";
  return members.find((m) => m.id === memberId)?.name ?? "Unknown";
}
