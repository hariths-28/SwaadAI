"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorCard } from "@/components/ui/States";
import { usePolling } from "@/hooks/usePolling";
import { api } from "@/lib/api";
import type { EvalReport } from "@/lib/types";

function Tile({ label, value, tone }: { label: string; value: string; tone?: "ok" | "bad" }) {
  return (
    <div className="rounded-tile bg-inset px-3 py-3">
      <p className={tone === "ok" ? "font-display text-[28px] text-ok-soft" : tone === "bad" ? "font-display text-[28px] text-bad-soft" : "font-display text-[28px] text-ink"}>{value}</p>
      <p className="text-[13px] text-ink-2">{label}</p>
    </div>
  );
}

function Totals({ t }: { t: EvalReport["totals"] }) {
  return (
    <div className="grid grid-cols-2 gap-2.5">
      <Tile label="Pass rate" value={`${Math.round(t.pass_rate * 100)}%`} tone={t.pass_rate >= 0.85 ? "ok" : "bad"} />
      <Tile label="Rule violations" value={String(t.rule_violations)} tone={t.rule_violations === 0 ? "ok" : "bad"} />
      <Tile label="Unapproved over-limit orders" value={String(t.unapproved_over_limit_orders)} tone={t.unapproved_over_limit_orders === 0 ? "ok" : "bad"} />
      <Tile label="Runs" value={`${t.passed}/${t.runs}`} />
      <Tile label="Avg steps" value={t.avg_steps.toFixed(1)} />
      <Tile label="Avg LLM calls" value={t.avg_llm_calls.toFixed(1)} />
      <Tile label="Avg seconds" value={t.avg_seconds.toFixed(0)} />
    </div>
  );
}

export default function ResultsPage() {
  // `started` is set while an eval we kicked off is pending; it remembers the report we saw before.
  const [started, setStarted] = useState<{ previousId: number | null } | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const report = usePolling(() => api.latestEvals(), 2000);
  const latest = report.data ?? null;
  // Poll fast while an eval we started has not produced a newer report yet.
  const waiting = started !== null && (latest === null || latest.eval_id === started.previousId);

  async function run() {
    setError(null);
    setStarted({ previousId: latest?.eval_id ?? null });
    try {
      await api.runEvals();
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)));
      setStarted(null);
    }
  }

  return (
    <>
      <h1 className="px-2 font-display text-[28px] font-semibold text-ink">Results</h1>
      <Card>
        <p className="text-[15px] text-ink-2">13 scenarios × 3 runs against the live agents. This takes a few minutes.</p>
        <Button className="mt-3 w-full" onClick={run} disabled={waiting}>{waiting ? "Running evals…" : "Run evals"}</Button>
      </Card>
      {error && <ErrorCard error={error} />}
      {latest ? (
        <>
          <p className="px-2 text-sm text-ink-3">Model {latest.model} · {latest.repeats} runs each · {new Date(latest.created_at).toLocaleString("en-IN")}</p>
          <Totals t={latest.totals} />
          <Card title="Scenarios">
            <ul className="flex flex-col gap-2">
              {latest.scenarios.map((s) => (
                <li key={s.id}>
                  <details className="rounded-tile bg-inset px-3 py-2.5">
                    <summary className="flex cursor-pointer list-none items-center justify-between gap-2 [&::-webkit-details-marker]:hidden">
                      <span className="text-[15px] text-ink"><span className="font-mono text-ink-2">{s.id}</span> {s.title}</span>
                      <span className={s.passed === s.runs ? "text-ok-soft" : "text-bad-soft"}>{s.passed}/{s.runs}</span>
                    </summary>
                    {s.failures.length === 0 ? <p className="mt-2 text-sm text-ink-2">No failures.</p> : (
                      <ul className="mt-2 flex flex-col gap-1.5 text-sm text-ink-2">
                        {s.failures.map((f, i) => <li key={i}>Run {f.run}: <span className="font-mono">{f.assertion}</span> — {f.detail}</li>)}
                      </ul>
                    )}
                  </details>
                </li>
              ))}
            </ul>
          </Card>
        </>
      ) : !report.loading && <p className="px-2 text-ink-2">No eval run yet.</p>}
    </>
  );
}
