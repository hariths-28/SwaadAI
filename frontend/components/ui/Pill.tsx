import clsx from "clsx";
import type { ComponentPropsWithoutRef } from "react";

type Tone = "neutral" | "amber" | "ok" | "bad" | "call";

const TONES: Record<Tone, string> = {
  neutral: "bg-surface-strong text-ink-2",
  amber: "bg-amber/20 text-amber",
  ok: "bg-ok/30 text-ok-soft",
  bad: "bg-bad/25 text-bad-soft",
  call: "bg-call/20 text-call",
};

export function Pill({ tone = "neutral", className, ...rest }: ComponentPropsWithoutRef<"span"> & { tone?: Tone }) {
  return (
    <span
      {...rest}
      className={clsx("inline-flex items-center rounded-full px-3 py-1 text-[13px] leading-none", TONES[tone], className)}
    />
  );
}
