import clsx from "clsx";
import { percent } from "@/lib/format";

interface ProgressProps {
  value: number;
  max: number;
  label: string;
  tone?: "cream" | "ok" | "amber" | "bad";
  className?: string;
}

const FILL = { cream: "bg-cream", ok: "bg-ok", amber: "bg-amber", bad: "bg-bad" } as const;

export function Progress({ value, max, label, tone = "cream", className }: ProgressProps) {
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={Math.min(value, max)}
      className={clsx("h-3 overflow-hidden rounded-full bg-inset", className)}
    >
      <div className={clsx("h-full rounded-full transition-[width] duration-500", FILL[tone])} style={{ width: `${percent(value, max)}%` }} />
    </div>
  );
}
