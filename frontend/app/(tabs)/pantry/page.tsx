"use client";

import { PantryRow } from "@/components/pantry/PantryRow";
import { EmptyCard, ErrorCard, LoadingCard } from "@/components/ui/States";
import { usePolling } from "@/hooks/usePolling";
import { api } from "@/lib/api";

export default function PantryPage() {
  const { data, error, loading, refresh } = usePolling(() => api.pantry(), 5000);
  const items = [...(data ?? [])].sort((a, b) => a.days_left - b.days_left);

  return (
    <>
      <h1 className="px-2 font-display text-[28px] font-semibold text-ink">Pantry</h1>
      <p className="-mt-1 px-2 text-sm text-ink-2">Lowest first. Hollow dot = the agent is only estimating.</p>
      {error && !data && <ErrorCard error={error} onRetry={refresh} />}
      {loading && !data && !error && <LoadingCard />}
      {data && items.length === 0 && <EmptyCard title="Pantry is empty" hint="Run the morning agent so the cook can confirm stock." />}
      <ul className="flex flex-col gap-2.5">
        {items.map((item) => <PantryRow key={item.item_id} item={item} onSaved={refresh} />)}
      </ul>
    </>
  );
}
