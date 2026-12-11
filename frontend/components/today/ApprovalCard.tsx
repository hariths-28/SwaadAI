"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { formatInr } from "@/lib/format";
import type { OrderLine, TodayView } from "@/lib/types";
import { Button } from "../ui/Button";
import { Card, Tile } from "../ui/Card";
import { Pill } from "../ui/Pill";

interface Props {
  escalation: NonNullable<TodayView["escalation"]>;
  lines: OrderLine[];
  totalInr: number | null;
  itemNames: Record<string, string>;
  onDone: () => void;
}

export function ApprovalCard({ escalation, lines, totalInr, itemNames, onDone }: Props) {
  const [note, setNote] = useState("");
  const [showNote, setShowNote] = useState(false);
  const [busy, setBusy] = useState<"approve" | "reject" | null>(null);
  const [error, setError] = useState<string | null>(null);

  // The agent's message may carry its own headline on line 1; the body is the rest.
  const body = escalation.message.split("\n").slice(escalation.message.includes("\n") ? 1 : 0).join(" ").trim();

  async function reply(kind: "approve" | "reject") {
    setBusy(kind);
    setError(null);
    try {
      const comment = note.trim() || undefined;
      if (kind === "approve") await api.approve(escalation.id, comment);
      else await api.reject(escalation.id, comment);
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn’t send your answer");
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card aria-labelledby="approval-title" className="border-line">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[12px] uppercase tracking-[0.14em] text-ink-3">Needs your approval</p>
        <Pill>Waiting for you</Pill>
      </div>
      <h2 id="approval-title" className="mt-2 font-display text-[27px] font-semibold leading-tight text-ink">
        {totalInr !== null ? `Approve ${formatInr(totalInr)} order?` : "Approve this order?"}
      </h2>
      {body && <p className="mt-1 text-[15px] text-ink-2">{body}</p>}

      {lines.length > 0 && (
        <Tile className="mt-3 px-4 py-2.5 text-[15px] text-ink">
          {lines.map((l, i) => (
            <span key={l.item_id}>
              {i > 0 && <span className="text-ink-3"> · </span>}
              {itemNames[l.item_id] && <b lang="hi" className="font-hindi font-semibold">{itemNames[l.item_id]} </b>}
              {l.name_en}
              {l.qty_packs > 1 && ` ×${l.qty_packs}`}
            </span>
          ))}
        </Tile>
      )}

      <div className="mt-3 grid grid-cols-2 gap-3">
        <Button disabled={busy !== null} onClick={() => reply("approve")}>
          {busy === "approve" ? "Approving…" : "Approve"}
        </Button>
        <Button variant="outline" disabled={busy !== null} onClick={() => reply("reject")}>
          {busy === "reject" ? "Rejecting…" : "Reject"}
        </Button>
      </div>

      {showNote ? (
        <label className="mt-3 block text-sm text-ink-2">
          Note for the agent
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            maxLength={400}
            rows={2}
            placeholder="e.g. is hafte paneer mat lena"
            className="mt-1 w-full rounded-tile border border-line bg-inset px-3 py-2 text-base text-ink placeholder:text-ink-3"
          />
        </label>
      ) : (
        <Button variant="ghost" className="mt-2" onClick={() => setShowNote(true)}>
          Add a note
        </Button>
      )}
      {error && <p role="alert" className="mt-2 text-sm text-bad-soft">{error}</p>}
    </Card>
  );
}
