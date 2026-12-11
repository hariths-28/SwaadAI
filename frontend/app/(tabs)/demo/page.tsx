"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ErrorCard } from "@/components/ui/States";
import { USE_MOCK, api } from "@/lib/api";
import type { DemoFlags, ScenarioInfo } from "@/lib/types";

const input = "mt-1 min-h-12 w-full rounded-[16px] border border-line bg-inset px-4 text-base text-ink";

function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="flex min-h-12 cursor-pointer items-center justify-between gap-3 text-[16px] text-ink">
      {label}
      <input type="checkbox" role="switch" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-6 accent-[#dcc3b6]" />
    </label>
  );
}

export default function DemoPage() {
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [scenario, setScenario] = useState("");
  const [flags, setFlags] = useState<DemoFlags | null>(null);
  const [oos, setOos] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<Error | null>(null);

  useEffect(() => {
    api.scenarios().then((s) => setScenarios(s)).catch(() => undefined);
    api.flags().then((f) => { setFlags(f); setOos(f.out_of_stock.join(", ")); }).catch((e: Error) => setError(e));
  }, []);

  async function guard(label: string, fn: () => Promise<unknown>) {
    setError(null);
    setMessage(null);
    try {
      await fn();
      setMessage(label);
    } catch (e) {
      setError(e instanceof Error ? e : new Error(String(e)));
    }
  }

  const patch = (p: Partial<DemoFlags>) => guard("Flags updated", async () => setFlags(await api.setFlags(p)));

  return (
    <>
      <h1 className="px-2 font-display text-[28px] font-semibold text-ink">Demo controls</h1>
      {USE_MOCK && <p className="px-2 text-sm text-amber">Running on mock data (NEXT_PUBLIC_USE_MOCK).</p>}
      {error && <ErrorCard error={error} />}

      <Card title="Scenario">
        <label className="text-sm text-ink-2">Pick a scenario
          <select value={scenario} onChange={(e) => setScenario(e.target.value)} className={input}>
            <option value="">Default household</option>
            {scenarios.map((s) => <option key={s.id} value={s.id}>{s.id} · {s.title}</option>)}
          </select>
        </label>
        <div className="mt-3 grid grid-cols-2 gap-3">
          <Button variant="outline" onClick={() => guard("Demo reset", () => api.resetDemo(scenario || undefined))}>Reset</Button>
          <Button onClick={() => guard("Morning run started", () => api.runMorning(scenario || undefined))}>Run morning</Button>
        </div>
        {message && <p role="status" className="mt-2 text-sm text-ok-soft">{message}</p>}
      </Card>

      {flags && (
        <Card title="Flags">
          <Toggle label="Pincode is served" checked={flags.pincode_ok} onChange={(v) => patch({ pincode_ok: v })} />
          <Toggle label="Rider available" checked={flags.rider_available} onChange={(v) => patch({ rider_available: v })} />
          <form className="mt-2" onSubmit={(e) => { e.preventDefault(); void patch({ out_of_stock: oos.split(",").map((s) => s.trim()).filter(Boolean) }); }}>
            <label className="text-sm text-ink-2">Out of stock (item ids, comma separated)
              <input value={oos} onChange={(e) => setOos(e.target.value)} placeholder="toor_dal, paneer" className={input} />
            </label>
            <Button type="submit" variant="outline" className="mt-2 min-h-11 text-base">Apply</Button>
          </form>
          <label className="mt-3 block text-sm text-ink-2">Pretend today is
            <input type="date" value={flags.today ?? ""} onChange={(e) => e.target.value && patch({ today: e.target.value })} className={input} />
          </label>
        </Card>
      )}

      <Card title="Open">
        <ul className="flex flex-col text-[17px]">
          <li><Link className="flex min-h-12 items-center underline underline-offset-4" href="/call">Cook call screen →</Link></li>
          <li><Link className="flex min-h-12 items-center underline underline-offset-4" href="/agent">Agent trace →</Link></li>
          <li><Link className="flex min-h-12 items-center underline underline-offset-4" href="/results">Eval results →</Link></li>
        </ul>
      </Card>
    </>
  );
}
