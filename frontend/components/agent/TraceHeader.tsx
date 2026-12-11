"use client";

import clsx from "clsx";
import { useNow } from "@/hooks/useNow";
import { elapsedSeconds, formatClock } from "@/lib/format";
import { runStatusLabel, type AgentFilter } from "@/lib/trace";
import type { AgentRunView } from "@/lib/types";
import { Pill } from "../ui/Pill";

const FILTERS: { id: AgentFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "ops", label: "Ops" },
  { id: "call", label: "Call" },
];
const TONE = { running: "call", waiting: "amber", done: "ok", failed: "bad", idle: "neutral" } as const;

interface Props {
  run: AgentRunView | null;
  filter: AgentFilter;
  onFilter: (f: AgentFilter) => void;
}

export function TraceHeader({ run, filter, onFilter }: Props) {
  const active = run?.status === "RUNNING" || run?.status === "WAITING";
  const now = useNow(1000, active);
  const status = runStatusLabel(run);
  const seconds = run && now ? elapsedSeconds(run.started_at, run.ended_at, now) : 0;

  return (
    <header className="rounded-[26px] border border-line bg-surface px-4 py-3.5">
      <div className="flex items-center justify-between gap-3">
        <h1 className="font-display text-[26px] font-semibold leading-none text-ink">Agent trace</h1>
        <Pill tone={TONE[status.tone]} aria-live="polite">{status.label}</Pill>
      </div>
      <div className="mt-2 flex items-center justify-between gap-3">
        <p className="text-[13px] leading-snug text-ink-3">
          {run ? `${run.steps} ${run.steps === 1 ? "step" : "steps"} · ${run.llm_calls} LLM ${run.llm_calls === 1 ? "call" : "calls"} · ${formatClock(seconds)}` : "No run yet"}
        </p>
        <div role="group" aria-label="Filter by agent" className="flex gap-1.5">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              type="button"
              aria-pressed={filter === f.id}
              onClick={() => onFilter(f.id)}
              className={clsx(
                "min-h-8 rounded-full border px-3 text-[13px] transition-colors",
                filter === f.id ? "border-cream bg-cream text-cream-ink" : "border-line text-ink-2 hover:text-ink",
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>
    </header>
  );
}
