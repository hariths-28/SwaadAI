"use client";

import { Card } from "@/components/ui/Card";
import { Pill } from "@/components/ui/Pill";
import { EmptyCard, ErrorCard, LoadingCard } from "@/components/ui/States";
import { usePolling } from "@/hooks/usePolling";
import { api } from "@/lib/api";
import { formatInr, humanize } from "@/lib/format";

const TONE: Record<string, "ok" | "amber" | "bad" | "neutral"> = {
  PLACED: "ok", DELIVERED: "ok", DRAFT: "neutral", WAITING_APPROVAL: "amber", PENDING_APPROVAL: "amber", REJECTED: "bad", BLOCKED: "bad", CANCELLED: "bad",
};

function formatDate(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export default function OrdersPage() {
  const { data, error, loading, refresh } = usePolling(() => api.orders(), 5000);
  return (
    <>
      <h1 className="px-2 font-display text-[28px] font-semibold text-ink">Orders</h1>
      {error && !data && <ErrorCard error={error} onRetry={refresh} />}
      {loading && !data && !error && <LoadingCard />}
      {data && data.length === 0 && <EmptyCard title="No orders yet" hint="Orders the agent places or asks you about will show up here." />}
      {data?.map((o) => (
        <Card key={o.id} title={formatDate(o.created_at)} aside={<span className="font-display text-xl text-ink">{formatInr(o.total_inr)}</span>}>
          <Pill tone={TONE[o.status] ?? "neutral"}>{humanize(o.status)}</Pill>
          <p className="mt-3 text-[15px] text-ink">{o.lines.map((l) => l.name_en).join(" · ") || "No items"}</p>
          {o.decision_reason && <p className="mt-2 text-sm text-ink-2">Because: {o.decision_reason}</p>}
          {(o.shop_order_id || o.waybill) && (
            <p className="mt-2 font-mono text-xs text-ink-3">{[o.shop_order_id, o.waybill].filter(Boolean).join(" · ")}</p>
          )}
        </Card>
      ))}
    </>
  );
}
