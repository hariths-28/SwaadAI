"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { runStatusLabel } from "@/lib/trace";
import type { AgentRunView } from "@/lib/types";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { Pill } from "../ui/Pill";

const TONE = { running: "call", waiting: "amber", done: "ok", failed: "bad", idle: "neutral" } as const;

export function RunMorningCard({ run, onChange }: { run: AgentRunView | null; onChange: () => void }) {
  const [busy, setBusy] = useState<"run" | "reset" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const status = runStatusLabel(run);
  const active = run?.status === "RUNNING" || run?.status === "WAITING";

  async function act(kind: "run" | "reset") {
    setBusy(kind);
    setError(null);
    try {
      if (kind === "run") await api.runMorning();
      else await api.resetDemo();
      onChange();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card>
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-[12px] uppercase tracking-[0.14em] text-ink-3">Morning agent</p>
          <Pill tone={TONE[status.tone]} className="mt-1.5 whitespace-nowrap" aria-live="polite">{status.label}</Pill>
        </div>
        <div className="flex flex-col items-end">
          <Button onClick={() => act("run")} disabled={busy !== null || active} className="min-h-12 px-6 text-base">
            {busy === "run" ? "Starting…" : active ? "Running…" : "Run morning"}
          </Button>
          <Button variant="ghost" className="text-sm" disabled={busy !== null} onClick={() => act("reset")}>
            Reset demo
          </Button>
        </div>
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-bad-soft">{error}</p>}
    </Card>
  );
}
