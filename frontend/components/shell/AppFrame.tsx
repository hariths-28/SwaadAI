"use client";

import clsx from "clsx";
import { usePathname } from "next/navigation";
import { Lotus } from "./Lotus";
import { TabBar } from "./TabBar";

/** Phone-width column with the wordmark and bottom tab bar. The Agent page widens on laptops. */
export function AppFrame({ children }: { children: React.ReactNode }) {
  const wide = usePathname().startsWith("/agent");
  return (
    <div className={clsx("mx-auto w-full px-3 pt-[max(12px,env(safe-area-inset-top))]", wide ? "max-w-[430px] lg:max-w-5xl" : "max-w-[430px]")}>
      <div className="min-h-[calc(100dvh-24px)] rounded-[36px] border border-line bg-white/[0.04] px-3 pb-32 pt-4 backdrop-blur-[2px]">
        <header className="mb-4 flex items-center justify-center gap-3 text-rose/70">
          <Lotus className="h-5 w-6" />
          <span className="font-brand text-[24px] leading-none">swaad.ai</span>
          <Lotus className="h-5 w-6" />
        </header>
        <main className="flex flex-col gap-3">{children}</main>
      </div>
      <TabBar />
    </div>
  );
}
