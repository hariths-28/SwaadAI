import clsx from "clsx";
import type { ComponentPropsWithoutRef, ReactNode } from "react";

interface CardProps extends Omit<ComponentPropsWithoutRef<"section">, "title"> {
  title?: ReactNode;
  /** small text on the right of the title row, e.g. "1 of 3 complete" */
  aside?: ReactNode;
  /** Hindi titles use the sans stack, English titles the display serif */
  hindiTitle?: boolean;
}

export function Card({ title, aside, hindiTitle, className, children, ...rest }: CardProps) {
  return (
    <section
      {...rest}
      className={clsx("rounded-card border border-line bg-surface p-4 backdrop-blur-sm animate-rise", className)}
    >
      {(title || aside) && (
        <header className="mb-3 flex items-baseline justify-between gap-3">
          {title && (
            <h2
              className={clsx(
                "text-ink",
                hindiTitle ? "font-hindi text-[22px] font-semibold" : "font-display text-[24px] font-semibold leading-tight",
              )}
            >
              {title}
            </h2>
          )}
          {aside && <span className="shrink-0 text-sm text-ink-3">{aside}</span>}
        </header>
      )}
      {children}
    </section>
  );
}

/** Darker rounded block nested inside a Card. */
export function Tile({ className, ...rest }: ComponentPropsWithoutRef<"div">) {
  return <div {...rest} className={clsx("rounded-tile bg-inset", className)} />;
}
