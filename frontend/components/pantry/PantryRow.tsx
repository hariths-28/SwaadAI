"use client";

import clsx from "clsx";
import { Pencil } from "lucide-react";
import { useState } from "react";
import { api } from "@/lib/api";
import { formatDay, formatDaysLeft, stockLevel, formatQty } from "@/lib/format";
import type { PantryItem } from "@/lib/types";
import { Button } from "../ui/Button";
import { Progress } from "../ui/Progress";

const TONE = { ok: "ok", low: "amber", out: "bad" } as const;

export function PantryRow({ item, onSaved }: { item: PantryItem; onSaved: () => void }) {
  const [editing, setEditing] = useState(false);
  const [qty, setQty] = useState(formatQty(item.qty));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const level = stockLevel(item.days_left);
  const confirmed = item.confidence >= 0.6;

  async function save() {
    const value = Number(qty);
    if (!Number.isFinite(value) || value < 0) {
      setError("Enter a number, 0 or more");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await api.updatePantry(item.item_id, { qty: value });
      setEditing(false);
      onSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn’t save");
    } finally {
      setSaving(false);
    }
  }

  return (
    <li className="rounded-[22px] border border-line bg-surface px-4 py-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-[17px] text-ink">
            <span lang="hi" className="font-hindi font-semibold">{item.name_hi}</span>
            <span className="text-ink-3"> · </span>
            {item.name_en}
          </p>
          <p className="mt-0.5 flex items-center gap-2 text-sm text-ink-2">
            <span
              role="img"
              aria-label={confirmed ? "Recently confirmed" : "Estimate"}
              className={clsx("inline-block size-2.5 rounded-full border border-cream", confirmed && "bg-cream")}
            />
            {formatQty(item.qty)} {item.unit} · {formatDaysLeft(item.days_left)} left · confirmed {formatDay(item.last_confirmed)}
          </p>
        </div>
        <button
          type="button"
          onClick={() => setEditing((e) => !e)}
          aria-label={`Edit ${item.name_en}`}
          className="grid size-11 shrink-0 place-items-center rounded-full text-ink-2 hover:bg-surface-strong hover:text-ink"
        >
          <Pencil size={17} aria-hidden="true" />
        </button>
      </div>
      <Progress value={Math.min(item.days_left, 7)} max={7} label={`${item.name_en} days left`} tone={TONE[level]} className="mt-2.5 h-2" />

      {editing && (
        <form className="mt-3 flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); void save(); }}>
          <label className="flex-1 text-sm text-ink-2">
            Quantity ({item.unit})
            <input
              inputMode="decimal"
              value={qty}
              onChange={(e) => setQty(e.target.value)}
              className="mt-1 min-h-12 w-full rounded-[16px] border border-line bg-inset px-4 text-base text-ink"
            />
          </label>
          <Button type="submit" disabled={saving} className="min-h-12 px-5 text-base">{saving ? "Saving…" : "Save"}</Button>
        </form>
      )}
      {error && <p role="alert" className="mt-2 text-sm text-bad-soft">{error}</p>}
    </li>
  );
}

