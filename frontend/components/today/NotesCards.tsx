import clsx from "clsx";
import type { TodayView } from "@/lib/types";
import { Card } from "../ui/Card";

export function NotificationsCard({ items }: { items: TodayView["notifications"] }) {
  if (items.length === 0) return null;
  return (
    <Card title="Notifications">
      <ul className="flex flex-col gap-2">
        {items.map((n) => (
          <li key={n.id} className={clsx("rounded-tile bg-inset px-3 py-2 text-[15px]", n.kind === "warning" ? "text-amber" : "text-ink")}>
            {n.message}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function SummaryCard({ summary }: { summary: string | null }) {
  if (!summary) return null;
  return (
    <Card title="Summary" aside="from the agent">
      <p className="text-[15px] leading-relaxed text-ink">{summary}</p>
    </Card>
  );
}
