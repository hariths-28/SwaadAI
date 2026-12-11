"use client";

import { formatShortDate, initials } from "@/lib/format";

export function Greeting({ householdName }: { householdName: string | undefined }) {
  // Server and browser can disagree on the date near midnight; the browser's wins.
  const date = formatShortDate(new Date());

  const first = householdName?.split(/\s+/)[0]?.toLowerCase() ?? "";
  return (
    <div className="flex items-center justify-between rounded-full border border-line bg-surface px-6 py-3">
      <div>
        <h1 className="font-display text-[26px] font-bold leading-none text-ink">namaste {first}</h1>
        <p className="mt-1 font-display text-xs font-bold text-ink-2" suppressHydrationWarning>
          {`${date}, `}
          <span lang="hi">आज</span>
        </p>
      </div>
      <div
        aria-hidden="true"
        className="grid size-[58px] place-items-center rounded-full bg-cream/55 font-display text-xl text-cream-ink/80"
      >
        {initials(householdName ?? "")}
      </div>
    </div>
  );
}
