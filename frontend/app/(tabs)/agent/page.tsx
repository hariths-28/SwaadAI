"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowDownToLine } from "lucide-react";
import clsx from "clsx";
import { LivePanel } from "@/components/agent/LivePanel";
import { TraceHeader } from "@/components/agent/TraceHeader";
import { TraceRow } from "@/components/agent/TraceRow";
import { EmptyCard, ErrorCard } from "@/components/ui/States";
import { usePolling } from "@/hooks/usePolling";
import { useToday } from "@/hooks/useToday";
import { useTrace } from "@/hooks/useTrace";
import { api } from "@/lib/api";
import { filterEvents, type AgentFilter } from "@/lib/trace";

export default function AgentPage() {
  const { data: run, error } = usePolling(() => api.latestRun(), 1500);
  const { data: today } = useToday();
  const [filter, setFilter] = useState<AgentFilter>("all");
  const [follow, setFollow] = useState(true);
  const bottom = useRef<HTMLDivElement>(null);

  const active = run?.status === "RUNNING" || run?.status === "WAITING";
  const events = useTrace(run?.id, active);
  const visible = useMemo(() => filterEvents(events, filter), [events, filter]);

  useEffect(() => {
    if (follow) bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [visible.length, follow]);

  return (
    <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start lg:gap-4">
      <div className="flex min-w-0 flex-col gap-3">
        <TraceHeader run={run ?? null} filter={filter} onFilter={setFilter} />
        {error && !run && <ErrorCard error={error} />}
        {!run && !error && <EmptyCard title="No run yet" hint="Press “Run morning” on the Today tab to watch the agents think." />}

        {run && (
          <section aria-label="Agent timeline" aria-live="polite" className="flex flex-col gap-2.5 rounded-[26px] border border-line bg-surface p-3">
            {visible.map((e) => (
              <div key={e.id} className="animate-rise"><TraceRow event={e} /></div>
            ))}
            {visible.length === 0 && <p className="px-1 py-2 text-ink-2">Waiting for the first step…</p>}
            <div ref={bottom} />
          </section>
        )}

        <button
          type="button"
          aria-pressed={follow}
          onClick={() => setFollow((f) => !f)}
          className={clsx(
            "fixed bottom-24 right-4 z-10 flex min-h-11 items-center gap-1.5 rounded-full border px-4 text-[13px] backdrop-blur-md lg:right-[max(1rem,calc(50%-26rem))]",
            follow ? "border-cream bg-cream text-cream-ink" : "border-line bg-bg/80 text-ink-2",
          )}
        >
          <ArrowDownToLine size={15} aria-hidden="true" /> Auto-scroll {follow ? "on" : "off"}
        </button>
      </div>

      <div className="mt-3 hidden lg:mt-0 lg:block">
        <LivePanel events={events} today={today} />
      </div>
    </div>
  );
}
