"use client";

import { useRef, useState } from "react";
import { RULE_TYPES, WEEKDAYS } from "@/lib/settings";
import type { HouseholdMember, HouseholdRule, RuleType } from "@/lib/types";
import { Button } from "../ui/Button";

const field = "mt-1 min-h-12 w-full rounded-[16px] border border-line bg-inset px-4 text-base text-ink placeholder:text-ink-3";

interface Props {
  members: HouseholdMember[];
  onAdd: (rule: HouseholdRule) => void;
}

export function AddRuleDialog({ members, onAdd }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [memberId, setMemberId] = useState<string>("");
  const [type, setType] = useState<RuleType>("exclude_tag");
  const [value, setValue] = useState("");
  const [weekday, setWeekday] = useState(1);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const v = value.trim().toLowerCase().replace(/\s+/g, "_");
    if (!v) {
      setError("Enter what to avoid, e.g. non_veg or paneer");
      return;
    }
    onAdd({
      member_id: memberId ? Number(memberId) : null,
      type,
      value: v,
      weekday: type === "weekday_exclude_tag" ? weekday : null,
      note: note.trim(),
      active: true,
    });
    setValue("");
    setNote("");
    setError(null);
    ref.current?.close();
  }

  return (
    <>
      <Button variant="outline" className="min-h-11 text-base" onClick={() => ref.current?.showModal()}>+ Add rule</Button>
      <dialog ref={ref} aria-labelledby="rule-title" className="m-auto w-[min(380px,calc(100vw-24px))] rounded-[28px] border border-line bg-bg p-5 text-ink backdrop:bg-black/60">
        <form onSubmit={submit} className="flex flex-col gap-3">
          <h2 id="rule-title" className="font-display text-2xl font-semibold">Add a rule</h2>
          <label className="text-sm text-ink-2">For
            <select value={memberId} onChange={(e) => setMemberId(e.target.value)} className={field}>
              <option value="">Whole family</option>
              {members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
            </select>
          </label>
          <label className="text-sm text-ink-2">Rule type
            <select value={type} onChange={(e) => setType(e.target.value as RuleType)} className={field}>
              {RULE_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </label>
          <label className="text-sm text-ink-2">{type === "exclude_ingredient" ? "Ingredient id" : "Tag"}
            <input value={value} onChange={(e) => setValue(e.target.value)} placeholder={type === "exclude_ingredient" ? "paneer" : "added_sugar"} className={field} />
          </label>
          {type === "weekday_exclude_tag" && (
            <label className="text-sm text-ink-2">Weekday
              <select value={weekday} onChange={(e) => setWeekday(Number(e.target.value))} className={field}>
                {WEEKDAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}
              </select>
            </label>
          )}
          <label className="text-sm text-ink-2">Note (optional)
            <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={200} placeholder="Diabetic" className={field} />
          </label>
          {error && <p role="alert" className="text-sm text-bad-soft">{error}</p>}
          <div className="mt-1 grid grid-cols-2 gap-3">
            <Button type="submit">Add</Button>
            <Button variant="outline" onClick={() => ref.current?.close()}>Cancel</Button>
          </div>
        </form>
      </dialog>
    </>
  );
}
