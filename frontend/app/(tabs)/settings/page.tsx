"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { AddRuleDialog } from "@/components/settings/AddRuleDialog";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Pill } from "@/components/ui/Pill";
import { ErrorCard, LoadingCard } from "@/components/ui/States";
import { usePolling } from "@/hooks/usePolling";
import { api } from "@/lib/api";
import { formatInr, humanize } from "@/lib/format";
import { memberName, ruleLabel, validateHousehold } from "@/lib/settings";
import type { Household, HouseholdRule, Settings } from "@/lib/types";

const input = "mt-1 min-h-12 w-full rounded-[16px] border border-line bg-inset px-4 text-base text-ink aria-[invalid=true]:border-bad";

function Field({ label, error, children }: { label: string; error?: string; children: React.ReactNode }) {
  return (
    <label className="block text-sm text-ink-2">
      {label}
      {children}
      {error && <span role="alert" className="mt-1 block text-bad-soft">{error}</span>}
    </label>
  );
}

export default function SettingsPage() {
  const [draft, setDraft] = useState<Settings | null>(null);
  const [loadError, setLoadError] = useState<Error | null>(null);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const proposals = usePolling(() => api.ruleProposals(), 4000);

  useEffect(() => {
    api.settings().then(setDraft).catch((e: Error) => setLoadError(e));
  }, []);

  if (loadError && !draft) return <ErrorCard error={loadError} />;
  if (!draft) return <LoadingCard />;

  const h = draft.household;
  const errors = validateHousehold(h);
  const hasErrors = Object.keys(errors).length > 0;

  const setHousehold = <K extends keyof Household>(key: K, value: Household[K]) => {
    setDraft({ ...draft, household: { ...h, [key]: value } });
    setDirty(true);
    setSaveMsg(null);
  };
  const setRules = (rules: HouseholdRule[]) => {
    setDraft({ ...draft, rules });
    setDirty(true);
    setSaveMsg(null);
  };
  const num = (v: string) => (v === "" ? 0 : Number(v));

  async function save() {
    if (!draft || hasErrors) return;
    setSaving(true);
    try {
      setDraft(await api.saveSettings(draft));
      setDirty(false);
      setSaveMsg({ ok: true, text: "Saved" });
    } catch (e) {
      setSaveMsg({ ok: false, text: e instanceof Error ? e.message : "Couldn’t save" });
    } finally {
      setSaving(false);
    }
  }

  const pending = proposals.data?.filter((p) => p.status === "PENDING") ?? [];

  return (
    <>
      <h1 className="px-2 font-display text-[28px] font-semibold text-ink">Settings</h1>

      <Card title="Family & rules">
        <ul className="flex flex-col gap-3">
          {draft.members.map((m) => (
            <li key={m.id}>
              <p className="text-[16px] text-ink">{m.name} <span className="text-ink-3">· {m.age}</span></p>
              <ul className="mt-1.5 flex flex-wrap gap-1.5">
                {draft.rules.map((r, i) => r.member_id === m.id && (
                  <li key={r.id ?? `new-${i}`}>
                    <Pill className="gap-1.5 pr-1.5">
                      {ruleLabel(r)}
                      <button type="button" aria-label={`Remove rule ${ruleLabel(r)}`} onClick={() => setRules(draft.rules.filter((x) => x !== r))}
                        className="grid size-6 place-items-center rounded-full hover:bg-white/10"><X size={13} aria-hidden="true" /></button>
                    </Pill>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
        {draft.rules.some((r) => r.member_id === null) && (
          <div className="mt-3 border-t border-line/50 pt-3">
            <p className="text-sm text-ink-2">Whole family</p>
            <ul className="mt-1.5 flex flex-wrap gap-1.5">
              {draft.rules.map((r, i) => r.member_id === null && (
                <li key={r.id ?? `new-${i}`}>
                  <Pill className="gap-1.5 pr-1.5">
                    {ruleLabel(r)}
                    <button type="button" aria-label={`Remove rule ${ruleLabel(r)}`} onClick={() => setRules(draft.rules.filter((x) => x !== r))}
                      className="grid size-6 place-items-center rounded-full hover:bg-white/10"><X size={13} aria-hidden="true" /></button>
                  </Pill>
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="mt-4"><AddRuleDialog members={draft.members} onAdd={(r) => setRules([...draft.rules, r])} /></div>
      </Card>

      <Card title="Limits">
        <div className="grid grid-cols-2 gap-3">
          <Field label="Auto-order limit (₹)" error={errors.auto_limit_inr}>
            <input inputMode="numeric" value={h.auto_limit_inr || ""} aria-invalid={!!errors.auto_limit_inr} onChange={(e) => setHousehold("auto_limit_inr", num(e.target.value))} className={input} />
          </Field>
          <Field label="Weekly budget (₹)" error={errors.weekly_budget_inr}>
            <input inputMode="numeric" value={h.weekly_budget_inr || ""} aria-invalid={!!errors.weekly_budget_inr} onChange={(e) => setHousehold("weekly_budget_inr", num(e.target.value))} className={input} />
          </Field>
        </div>
        <p className="mt-2 text-sm text-ink-3">Orders up to {formatInr(h.auto_limit_inr)} are placed automatically; larger ones ask you first.</p>
      </Card>

      <Card title="Cook & delivery">
        <div className="flex flex-col gap-3">
          <Field label="Household name" error={errors.name}>
            <input value={h.name} aria-invalid={!!errors.name} onChange={(e) => setHousehold("name", e.target.value)} className={input} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Cook name" error={errors.cook_name}>
              <input value={h.cook_name} aria-invalid={!!errors.cook_name} onChange={(e) => setHousehold("cook_name", e.target.value)} className={input} />
            </Field>
            <Field label="Salutation" error={errors.cook_salutation}>
              <input value={h.cook_salutation} aria-invalid={!!errors.cook_salutation} onChange={(e) => setHousehold("cook_salutation", e.target.value)} className={input} />
            </Field>
            <Field label="Call time" error={errors.call_time}>
              <input type="time" value={h.call_time} aria-invalid={!!errors.call_time} onChange={(e) => setHousehold("call_time", e.target.value)} className={input} />
            </Field>
            <Field label="Pincode" error={errors.pincode}>
              <input inputMode="numeric" maxLength={6} value={h.pincode} aria-invalid={!!errors.pincode} onChange={(e) => setHousehold("pincode", e.target.value.replace(/\D/g, ""))} className={input} />
            </Field>
          </div>
        </div>
      </Card>

      {pending.length > 0 && (
        <Card title="Rule proposals" aside="from the agent">
          <ul className="flex flex-col gap-3">
            {pending.map((p) => (
              <li key={p.id} className="rounded-tile bg-inset p-3">
                <p className="text-[15px] text-ink">
                  {memberName(draft.members, null) === "Whole family" && !p.member_name ? "Family" : p.member_name}: avoid <b>{humanize(p.value)}</b>
                </p>
                <p className="mt-1 text-sm text-ink-2">{p.reason}</p>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <Button className="min-h-11 text-base" onClick={async () => { await api.resolveRuleProposal(p.id, true); await proposals.refresh(); const s = await api.settings(); setDraft(s); }}>Accept</Button>
                  <Button variant="outline" className="min-h-11 text-base" onClick={async () => { await api.resolveRuleProposal(p.id, false); await proposals.refresh(); }}>Reject</Button>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <div className="sticky bottom-24 z-10 flex items-center gap-3 rounded-full border border-line bg-bg/90 p-2 backdrop-blur-md">
        <Button onClick={save} disabled={!dirty || hasErrors || saving} className="flex-1">{saving ? "Saving…" : "Save changes"}</Button>
        {saveMsg && <p role="status" className={saveMsg.ok ? "text-ok-soft" : "text-bad-soft"}>{saveMsg.text}</p>}
      </div>

      <Card title="More">
        <ul className="flex flex-col gap-1 text-[17px]">
          <li><Link className="flex min-h-11 items-center text-ink underline underline-offset-4" href="/results">Eval results →</Link></li>
          <li><Link className="flex min-h-11 items-center text-ink underline underline-offset-4" href="/demo">Demo controls →</Link></li>
        </ul>
      </Card>
    </>
  );
}
