import clsx from "clsx";
import type { ComponentPropsWithoutRef } from "react";

type Variant = "primary" | "outline" | "danger" | "ghost";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-cream text-cream-ink hover:bg-cream/90",
  outline: "border border-line text-ink hover:bg-surface-strong",
  danger: "bg-bad text-white hover:bg-bad/90",
  ghost: "text-ink-2 hover:text-ink underline underline-offset-4",
};

export function Button({
  variant = "primary",
  className,
  type = "button",
  ...rest
}: ComponentPropsWithoutRef<"button"> & { variant?: Variant }) {
  return (
    <button
      {...rest}
      type={type}
      className={clsx(
        "inline-flex min-h-12 items-center justify-center gap-2 rounded-[18px] px-5 text-lg font-medium transition-colors",
        "disabled:cursor-not-allowed disabled:opacity-50",
        variant === "ghost" && "min-h-11 px-1 text-base",
        VARIANTS[variant],
        className,
      )}
    />
  );
}
