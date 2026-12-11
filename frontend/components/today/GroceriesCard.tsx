import clsx from "clsx";
import { formatInr } from "@/lib/format";
import { ORDER_STAGES, orderStageIndex } from "@/lib/today";
import type { TodayView } from "@/lib/types";
import { Card } from "../ui/Card";

export function GroceriesCard({ order, escalationOpen }: { order: NonNullable<TodayView["draft_or_order"]>; escalationOpen: boolean }) {
  const stage = orderStageIndex(order.status, escalationOpen);
  return (
    <Card title="Groceries" aside={formatInr(order.total_inr)}>
      <ul className="divide-y divide-line/40 text-[15px]">
        {order.lines.map((l) => (
          <li key={l.item_id} className="flex justify-between gap-3 py-1.5">
            <span className="text-ink">{l.name_en}{l.qty_packs > 1 && <span className="text-ink-3"> ×{l.qty_packs}</span>}</span>
            <span className="text-ink-2">{formatInr(l.price_inr)}</span>
          </li>
        ))}
      </ul>
      <ol className="mt-3 flex items-center gap-1 text-[12px]" aria-label="Order status">
        {ORDER_STAGES.map((label, i) => (
          <li key={label} className={clsx("flex-1 rounded-full px-1 py-1.5 text-center", i <= stage ? "bg-cream text-cream-ink" : "bg-inset text-ink-3")}
              aria-current={i === stage ? "step" : undefined}>
            {label}
          </li>
        ))}
      </ol>
      {order.decision_reason && <p className="mt-3 text-sm text-ink-2">Because: {order.decision_reason}</p>}
    </Card>
  );
}
