import { formatInr } from "@/lib/format";
import type { TodayView } from "@/lib/types";
import { Card } from "../ui/Card";
import { Progress } from "../ui/Progress";

export function BudgetCard({ budget }: { budget: TodayView["budget"] }) {
  if (!budget || budget.amount_inr <= 0) {
    return (
      <Card title="Weekly budget">
        <p className="text-ink-2">No weekly hold yet.</p>
      </Card>
    );
  }
  const tone = budget.remaining_inr <= 0 ? "bad" : budget.spent_inr / budget.amount_inr > 0.85 ? "amber" : "cream";
  return (
    <Card title="Weekly budget" aside={<span className="text-[15px]">{formatInr(budget.spent_inr)} of {formatInr(budget.amount_inr)}</span>}>
      <Progress value={budget.spent_inr} max={budget.amount_inr} label="Weekly budget spent" tone={tone} />
      <p className="mt-2 text-sm text-ink-2">{formatInr(budget.remaining_inr)} left this week</p>
    </Card>
  );
}
