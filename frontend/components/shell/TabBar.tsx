"use client";

import clsx from "clsx";
import { Activity, Home, Receipt, Settings, ShoppingBasket } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

const TABS = [
  { href: "/", label: "Today", Icon: Home },
  { href: "/agent", label: "Agent", Icon: Activity },
  { href: "/pantry", label: "Pantry", Icon: ShoppingBasket },
  { href: "/orders", label: "Orders", Icon: Receipt },
  { href: "/settings", label: "Settings", Icon: Settings },
] as const;

/** Pages reached from Settings keep the Settings tab lit. */
const SETTINGS_CHILDREN = ["/results", "/demo"];

function activeIndex(pathname: string): number {
  if (pathname === "/") return 0;
  if (SETTINGS_CHILDREN.some((p) => pathname.startsWith(p))) return TABS.length - 1;
  return TABS.findIndex((t) => t.href !== "/" && pathname.startsWith(t.href));
}

export function TabBar() {
  const index = activeIndex(usePathname());
  return (
    <nav
      aria-label="Main"
      className="fixed inset-x-0 bottom-0 z-20 mx-auto w-[min(398px,calc(100vw-24px))] pb-[max(12px,env(safe-area-inset-bottom))]"
    >
      <ul className="relative flex items-center rounded-full border border-line bg-bg/80 px-2 py-1.5 backdrop-blur-md">
        {/* One pill that slides (with a slight overshoot) to the active tab. */}
        <li
          aria-hidden="true"
          className={clsx(
            "pointer-events-none absolute inset-y-1.5 left-2 w-[calc((100%-1rem)/5)] rounded-full bg-cream",
            "transition-[transform,opacity] duration-500 ease-[cubic-bezier(0.34,1.4,0.64,1)]",
            index < 0 && "opacity-0",
          )}
          style={{ transform: `translateX(${Math.max(index, 0) * 100}%)` }}
        />
        {TABS.map(({ href, label, Icon }, i) => {
          const active = i === index;
          return (
            <li key={href} className="relative flex-1">
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={clsx(
                  "flex min-h-12 flex-col items-center justify-center gap-0.5 rounded-full text-[11px] transition-colors duration-300",
                  active ? "text-cream-ink" : "text-ink-2 hover:text-ink",
                )}
              >
                <Icon size={19} strokeWidth={active ? 2.4 : 1.8} aria-hidden="true" />
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
