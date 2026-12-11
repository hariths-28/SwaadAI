"use client";

import { useEffect, useState } from "react";

/** Wall-clock ms, re-rendered every `intervalMs`. 0 on the server so SSR markup is stable. */
export function useNow(intervalMs = 1000, enabled = true): number {
  const [now, setNow] = useState(() => (typeof window === "undefined" ? 0 : Date.now()));
  useEffect(() => {
    if (!enabled) return;
    const t = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(t);
  }, [intervalMs, enabled]);
  return now;
}
