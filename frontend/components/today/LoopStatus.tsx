import clsx from "clsx";
import { Check } from "lucide-react";
import type { LoopStep } from "@/lib/today";
import { Card } from "../ui/Card";

export function LoopStatus({ steps }: { steps: LoopStep[] }) {
  const done = steps.filter((s) => s.done).length;
  const current = steps.findIndex((s) => !s.done);
  return (
    <Card title="Loop status" aside={`${done} of ${steps.length} complete`}>
      <ol className="grid grid-cols-3 gap-2 text-center">
        {steps.map((step, i) => (
          <li key={step.label} className="flex flex-col items-center gap-1.5">
            <span
              className={clsx(
                "grid size-9 place-items-center rounded-full border text-sm",
                step.done && "border-ok bg-ok text-white",
                !step.done && i === current && "border-cream bg-cream text-cream-ink",
                !step.done && i !== current && "border-line text-ink-2",
              )}
            >
              {step.done ? <Check size={16} aria-hidden="true" /> : i + 1}
              <span className="sr-only">{step.done ? "done" : "pending"}</span>
            </span>
            <span className="text-[13px] leading-tight text-ink-2">{step.label}</span>
          </li>
        ))}
      </ol>
    </Card>
  );
}
