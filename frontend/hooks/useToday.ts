"use client";

import { useMemo } from "react";
import { api } from "@/lib/api";
import { usePolling } from "./usePolling";

export function useToday(intervalMs = 1500) {
  return usePolling(() => api.today(), intervalMs);
}

/** item_id → Hindi name, fetched once from the pantry list. */
export function useItemNames(): Record<string, string> {
  const { data } = usePolling(() => api.pantry(), 60_000);
  return useMemo(() => Object.fromEntries((data ?? []).map((p) => [p.item_id, p.name_hi])), [data]);
}
