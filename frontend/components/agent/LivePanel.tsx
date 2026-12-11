import { detailText } from "@/lib/trace";
import type { TodayView, TraceEventView } from "@/lib/types";
import { Card } from "../ui/Card";
import { MenuCard } from "../today/MenuCard";

/** Laptop-only right column: live call transcript + today summary (PRD §19.3). */
export function LivePanel({ events, today }: { events: TraceEventView[]; today: TodayView | undefined }) {
  const transcript = events.filter((e) => e.kind === "say" || e.kind === "heard");
  return (
    <aside className="flex flex-col gap-3" aria-label="Live call and summary">
      <Card title="Live call">
        {transcript.length === 0 ? (
          <p className="text-ink-2">No call yet.</p>
        ) : (
          <ul className="flex max-h-72 flex-col gap-2 overflow-y-auto">
            {transcript.map((e) => (
              <li key={e.id} className={e.kind === "say" ? "text-right" : "text-left"}>
                <span lang="hi" className="inline-block rounded-[16px] bg-surface-strong px-3 py-1.5 font-hindi text-[15px] text-ink">
                  {detailText(e)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
      <MenuCard menu={today?.chosen_menu ?? null} />
      {today?.summary && (
        <Card title="Summary"><p className="text-[15px] text-ink">{today.summary}</p></Card>
      )}
    </aside>
  );
}
