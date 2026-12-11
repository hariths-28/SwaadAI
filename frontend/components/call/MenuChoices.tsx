import clsx from "clsx";
import type { Menu } from "@/lib/types";

interface Props {
  menus: Menu[];
  chosen: number | null;
  disabled: boolean;
  onPick: (index: number) => void;
}

/** Three large numbered cards with Hindi dish names; first card highlighted like the design. */
export function MenuChoices({ menus, chosen, disabled, onPick }: Props) {
  return (
    <ul className="flex flex-col gap-2.5" aria-label="Menu options">
      {menus.map((m) => {
        const selected = chosen === m.index;
        // Before a pick, the top suggestion is shown highlighted (as in the design).
        const highlighted = selected || (chosen === null && m.index === 1);
        return (
          <li key={m.index}>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onPick(m.index)}
              aria-pressed={selected}
              className={clsx(
                "flex min-h-[72px] w-full items-center gap-4 rounded-[22px] border px-4 py-3 text-left transition-colors",
                "disabled:cursor-not-allowed",
                highlighted ? "border-cream bg-cream text-cream-ink" : "border-line bg-surface text-ink hover:bg-surface-strong",
              )}
            >
              <span className="font-display text-[40px] font-semibold leading-none opacity-90" aria-hidden="true">{m.index}</span>
              <span className="min-w-0">
                <span lang="hi" className="block font-hindi text-[18px] font-semibold leading-snug">
                  {m.main.name_hi} + {m.side.name_hi}
                  {m.staple.id !== m.main.id && m.staple.course === "staple" && ` + ${m.staple.name_hi}`}
                </span>
                {m.why[0] && <span lang="hi" className={clsx("block font-hindi text-[13px]", highlighted ? "text-cream-ink/70" : "text-ink-2")}>{m.why[0]}</span>}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
