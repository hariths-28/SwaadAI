"use client";

import { ApprovalCard } from "@/components/today/ApprovalCard";
import { BudgetCard } from "@/components/today/BudgetCard";
import { Greeting } from "@/components/today/Greeting";
import { GroceriesCard } from "@/components/today/GroceriesCard";
import { LoopStatus } from "@/components/today/LoopStatus";
import { MenuCard } from "@/components/today/MenuCard";
import { NotificationsCard, SummaryCard } from "@/components/today/NotesCards";
import { RunMorningCard } from "@/components/today/RunMorningCard";
import { ErrorCard, LoadingCard } from "@/components/ui/States";
import { useItemNames, useToday } from "@/hooks/useToday";
import { usePolling } from "@/hooks/usePolling";
import { api } from "@/lib/api";
import { isAwaitingFamily, loopSteps } from "@/lib/today";

export default function TodayPage() {
  const { data: today, error, loading, refresh } = useToday();
  const { data: settings } = usePolling(() => api.settings(), 60_000);
  const itemNames = useItemNames();

  const awaiting = isAwaitingFamily(today);
  const order = today?.draft_or_order ?? null;

  return (
    <>
      <Greeting householdName={settings?.household.name} />
      {error && !today && <ErrorCard error={error} onRetry={refresh} />}
      {loading && !today && !error && <LoadingCard />}
      {today && (
        <>
          {awaiting && today.escalation && (
            <ApprovalCard
              escalation={today.escalation}
              lines={order?.lines ?? []}
              totalInr={order?.total_inr ?? null}
              itemNames={itemNames}
              onDone={refresh}
            />
          )}
          <RunMorningCard run={today.run} onChange={refresh} />
          <LoopStatus steps={loopSteps(today)} />
          <MenuCard menu={today.chosen_menu} />
          {order && <GroceriesCard order={order} escalationOpen={awaiting} />}
          <NotificationsCard items={today.notifications} />
          <BudgetCard budget={today.budget} />
          <SummaryCard summary={today.summary} />
        </>
      )}
    </>
  );
}
