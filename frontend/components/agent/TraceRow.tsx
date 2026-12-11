import clsx from "clsx";
import { AlertTriangle, Brain, Check, Pause, Play } from "lucide-react";
import {
  agentLabel, confidenceUpdates, detailText, handoffFocus, summarizeArgs, summarizeResult, waitLabel,
} from "@/lib/trace";
import type { TraceEventView } from "@/lib/types";
import { Progress } from "../ui/Progress";

const AGENT_TEXT = { ops: "text-amber", call: "text-call" } as const;
const AGENT_BORDER = { ops: "border-l-amber", call: "border-l-call" } as const;

function Json({ value }: { value: unknown }) {
  return (
    <pre className="mt-2 max-h-56 overflow-auto rounded-xl bg-black/25 p-2 font-mono text-xs leading-relaxed text-ink-2">
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}

function ConfidenceBar({ update }: { update: ReturnType<typeof confidenceUpdates>[number] }) {
  const low = update.confidence < 0.6;
  return (
    <div className="rounded-[18px] border border-line bg-surface px-3.5 py-3">
      <div className="flex items-baseline justify-between">
        <p className="font-display text-lg text-ink">
          Confidence · <span lang="hi" className="font-hindi">{update.name_hi ?? update.item_id}</span>
        </p>
        <p className="font-mono text-sm text-ink-2">{update.confidence.toFixed(2)}</p>
      </div>
      <Progress value={update.confidence} max={1} label={`Confidence for ${update.item_id}`} tone={low ? "amber" : "ok"} className="my-2 h-2.5" />
      <p className="text-sm text-ink-2">
        {update.qty != null ? `~${update.qty} ${update.unit ?? ""}`.trim() : "level only"}
        {low ? " · below 0.6, add to order" : ""}
      </p>
    </div>
  );
}

/** One timeline row. Layout and wording follow PRD §19.3 and the Figma "Agent trace" frame. */
export function TraceRow({ event }: { event: TraceEventView }) {
  const { kind, agent } = event;

  switch (kind) {
    case "start":
      return <p className="px-1 text-center text-xs text-ink-3">{agentLabel(agent)} run started</p>;

    case "thought":
      return (
        <div className={clsx("rounded-[16px] border-l-[3px] bg-inset px-3.5 py-2.5 text-[15px] leading-snug", AGENT_BORDER[agent])}>
          <Brain size={14} aria-hidden="true" className="mr-1.5 inline -translate-y-px text-ink-3" />
          <span className={clsx("font-medium", AGENT_TEXT[agent])}>{agentLabel(agent)} · </span>
          <em className="text-ink-2">{detailText(event)}</em>
        </div>
      );

    case "tool_call": {
      const args = event.detail.args;
      return (
        <details className="group rounded-[16px] bg-black/20 px-3.5 py-2.5">
          <summary className="cursor-pointer list-none font-mono text-[13px] text-ink [&::-webkit-details-marker]:hidden">
            <span className={AGENT_TEXT[agent]}>{event.name}</span>
            <span className="text-ink-2">({summarizeArgs(args)})</span>
          </summary>
          <Json value={args ?? {}} />
        </details>
      );
    }

    case "tool_result": {
      const confidences = confidenceUpdates(event);
      if (confidences.length > 0) {
        return <div className="flex flex-col gap-2">{confidences.map((u) => <ConfidenceBar key={u.item_id} update={u} />)}</div>;
      }
      return (
        <details className="rounded-[16px] bg-black/20 px-3.5 py-2.5">
          <summary className="cursor-pointer list-none text-[14px] text-ink [&::-webkit-details-marker]:hidden">
            <Check size={15} aria-hidden="true" className="mr-1.5 inline -translate-y-px text-ok-soft" />
            {summarizeResult(event.detail)}
            {event.duration_ms != null && <span className="ml-2 font-mono text-xs text-ink-3">{event.duration_ms} ms</span>}
          </summary>
          <Json value={event.detail} />
        </details>
      );
    }

    case "blocked":
      return (
        <div role="alert" className="rounded-[16px] border border-bad bg-bad/30 px-3.5 py-3 text-[14px] text-ink">
          <span className="font-mono font-medium uppercase tracking-wide">
            Blocked · {String(event.detail.reason_code ?? event.name ?? "")}
          </span>{" "}
          <span>{String(event.detail.reason ?? "")}</span>
        </div>
      );

    case "wait":
      return (
        <p className="flex items-center justify-center gap-1.5 border-t border-dashed border-amber/50 pt-3 text-[14px] text-amber">
          <Pause size={14} aria-hidden="true" /> Paused · {waitLabel(event.detail.waiting_for)}
        </p>
      );

    case "resume":
      return (
        <p className="flex items-center justify-center gap-1.5 border-t border-dashed border-ok/60 pt-3 text-[14px] text-ok-soft">
          <Play size={14} aria-hidden="true" />
          Resumed
          {event.detail.approved === true && " · family approved"}
          {event.detail.approved === false && " · family declined"}
          {typeof event.detail.call_summary === "string" && " with call summary"}
        </p>
      );

    case "say":
      return (
        <div className="flex justify-end">
          <p lang="hi" className="max-w-[85%] rounded-[18px] rounded-br-md bg-surface-strong px-3.5 py-2 font-hindi text-[15px] text-ink">
            {detailText(event)}
          </p>
        </div>
      );

    case "heard":
      return (
        <div className="flex justify-start">
          <p lang="hi" className="max-w-[85%] rounded-[18px] rounded-bl-md bg-surface px-3.5 py-2 font-hindi text-[15px] text-ink-2">
            {detailText(event)}
          </p>
        </div>
      );

    case "handoff": {
      const focus = handoffFocus(event);
      return (
        <div className="rounded-[16px] border border-ink-3/60 bg-surface px-3.5 py-2.5 text-[14px] text-ink">
          Ops → Call agent
          {focus.length > 0 && (
            <>
              {" · focus: "}
              <span lang="hi" className="font-hindi">{focus.join(", ")}</span>
            </>
          )}
        </div>
      );
    }

    case "fallback":
      return (
        <p className="rounded-[16px] border border-amber/50 bg-amber/10 px-3.5 py-2 text-[14px] text-amber">
          <AlertTriangle size={14} aria-hidden="true" className="mr-1.5 inline -translate-y-px" />
          Fallback script took over{event.name ? ` (${event.name})` : ""}
        </p>
      );

    case "error":
      return (
        <p role="alert" className="rounded-[16px] border border-bad/60 bg-bad/15 px-3.5 py-2 text-[14px] text-bad-soft">
          <AlertTriangle size={14} aria-hidden="true" className="mr-1.5 inline -translate-y-px" />
          {String(event.detail.error ?? event.detail.message ?? "Something went wrong")}
        </p>
      );

    case "done":
      return (
        <div className="rounded-[18px] border border-ok/60 bg-ok/20 px-3.5 py-3 text-[15px] text-ink">
          <p className="mb-1 text-[12px] uppercase tracking-[0.14em] text-ok-soft">Done</p>
          {String(event.detail.summary_en ?? event.detail.summary ?? "Run finished")}
        </div>
      );
  }
}
