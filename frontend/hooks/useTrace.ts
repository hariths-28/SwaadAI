"use client";

import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { mergeEvents } from "@/lib/trace";
import type { TraceEventView } from "@/lib/types";

/** Appends new trace events for a root run (polls `after_id`, PRD §9.4). */
export function useTrace(rootRunId: number | undefined, active: boolean, intervalMs = 1000) {
  const [events, setEvents] = useState<TraceEventView[]>([]);
  const lastId = useRef(0);
  const rootRef = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (rootRef.current !== rootRunId) {
      rootRef.current = rootRunId;
      lastId.current = 0;
      setEvents([]);
    }
    if (rootRunId === undefined) return;
    let cancelled = false;

    const tick = async () => {
      try {
        const fresh = await api.trace(rootRunId, lastId.current);
        if (cancelled || fresh.length === 0) return;
        lastId.current = Math.max(lastId.current, ...fresh.map((e) => e.id));
        setEvents((prev) => mergeEvents(prev, fresh));
      } catch {
        /* keep polling; the run header shows backend errors */
      }
    };

    void tick();
    if (!active) return () => { cancelled = true; };
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") void tick();
    }, intervalMs);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [rootRunId, active, intervalMs]);

  return events;
}
