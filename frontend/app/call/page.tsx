"use client";

import clsx from "clsx";
import { Phone, PhoneOff } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { CallControls } from "@/components/call/CallControls";
import { MenuChoices } from "@/components/call/MenuChoices";
import { Lotus } from "@/components/shell/Lotus";
import { usePolling } from "@/hooks/usePolling";
import { useSpeech } from "@/hooks/useSpeech";
import { useNow } from "@/hooks/useNow";
import { api } from "@/lib/api";
import { formatClock } from "@/lib/format";
import { MENU_PICK_TEXT } from "@/lib/speech";
import type { CurrentCall, Menu, TurnResponse } from "@/lib/types";

interface Caption {
  who: "agent" | "cook";
  text: string;
}

export default function CallPage() {
  const { data: current, error } = usePolling(() => api.currentCall(), 1000);
  const [answeredCall, setAnsweredCall] = useState<number | null>(null);
  const [captions, setCaptions] = useState<Caption[]>([]);
  const [menus, setMenus] = useState<Menu[]>([]);
  const [chosen, setChosen] = useState<number | null>(null);
  const [ended, setEnded] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [typing, setTyping] = useState(false);
  const [draft, setDraft] = useState("");
  const [failure, setFailure] = useState<string | null>(null);
  const [answeredAt, setAnsweredAt] = useState(0);
  const now = useNow(1000, answeredCall !== null && !ended);
  const captionEnd = useRef<HTMLDivElement>(null);
  const answering = useRef(false);
  const restoringCallId = useRef<number | null>(null);

  const callId = answeredCall ?? current?.call_id ?? null;

  const applyTurn = useCallback((res: TurnResponse, speak: (t: string) => void) => {
    setCaptions((c) => [...c, ...(res.transcript ? [{ who: "cook" as const, text: res.transcript }] : []), { who: "agent", text: res.reply_text }]);
    if (res.menus) setMenus(res.menus);
    if (res.chosen_menu_index) setChosen(res.chosen_menu_index);
    if (res.done) setEnded(true);
    if (res.reply_audio_url) void new Audio(res.reply_audio_url).play().catch(() => speak(res.reply_text));
    else speak(res.reply_text);
  }, []);

  const speechRef = useRef<ReturnType<typeof useSpeech> | null>(null);
  const sendText = useCallback(async (text: string) => {
    if (callId === null || !text.trim()) return;
    setThinking(true);
    setFailure(null);
    try {
      applyTurn(await api.sendTurn(callId, text.trim()), (t) => speechRef.current?.speak(t));
    } catch (e) {
      setFailure(e instanceof Error ? e.message : "Couldn’t send that. Try again.");
    } finally {
      setThinking(false);
    }
  }, [callId, applyTurn]);

  const speech = useSpeech(sendText);
  useEffect(() => {
    speechRef.current = speech;
  });

  useEffect(() => {
    captionEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [captions.length, thinking]);

  useEffect(() => {
    if (
      current?.status !== "IN_PROGRESS" ||
      answeredCall !== null ||
      answering.current ||
      restoringCallId.current === current.call_id
    ) return;

    const callId = current.call_id;
    restoringCallId.current = callId;
    let cancelled = false;

    api.callView(callId).then((view) => {
      if (cancelled) return;
      setCaptions(view.turns.map((turn) => ({ who: turn.speaker, text: turn.text })));
      setMenus(view.menus ?? []);
      setChosen(view.chosen_menu_index);
      setEnded(view.status === "ENDED" || view.status === "MISSED");
      setAnsweredCall(callId);
      setAnsweredAt(Date.now());
      setFailure(null);
    }).catch((e) => {
      if (cancelled) return;
      restoringCallId.current = null;
      setFailure(e instanceof Error ? e.message : "Couldn’t restore the call.");
    });

    return () => { cancelled = true; };
  }, [current?.call_id, current?.status, answeredCall]);

  async function answer(call: CurrentCall) {
    setFailure(null);
    answering.current = true;
    setThinking(true);
    try {
      const res = await api.answerCall(call.call_id);
      setCaptions([]);
      setMenus([]);
      setChosen(null);
      setEnded(false);
      setAnsweredCall(call.call_id);
      setAnsweredAt(Date.now());
      applyTurn(res, speech.speak);
    } catch (e) {
      setFailure(e instanceof Error ? e.message : "Couldn’t answer the call.");
    } finally {
      answering.current = false;
      setThinking(false);
    }
  }

  async function decline(call: CurrentCall) {
    setFailure(null);
    setThinking(true);
    try {
      await api.declineCall(call.call_id);
    } catch (e) {
      setFailure(e instanceof Error ? e.message : "Couldn’t decline the call.");
    } finally {
      setThinking(false);
    }
  }

  async function hangUp() {
    speech.stop();
    window.speechSynthesis?.cancel();
    setEnded(true);
  }

  function resetForNext() {
    setAnsweredCall(null);
    setCaptions([]);
    setMenus([]);
    setChosen(null);
    setEnded(false);
    setTyping(false);
  }

  const inCall = answeredCall !== null && !ended;
  const ringing = answeredCall === null && current?.status === "RINGING";
  // "Sunita didi", not just "didi"; falls back to whichever part the backend sent.
  const cookName = [current?.cook_name, current?.salutation].filter(Boolean).join(" ") || "Cook";
  const seconds = answeredAt && now ? Math.max(0, (now - answeredAt) / 1000) : 0;
  const chosenMenu = menus.find((m) => m.index === chosen) ?? null;

  return (
    <div className="mx-auto min-h-dvh w-full max-w-[430px] px-3 py-[max(12px,env(safe-area-inset-top))]">
      <div className="flex min-h-[calc(100dvh-24px)] flex-col rounded-[36px] border border-line bg-white/[0.04] px-3 pb-6 pt-4 backdrop-blur-[2px]">
        <header className="mb-4 flex items-center justify-center gap-3 text-rose/70">
          <Lotus className="h-5 w-6" />
          <span className="font-brand text-[24px] leading-none">swaad.ai</span>
          <Lotus className="h-5 w-6" />
        </header>

        {/* IDLE / MISSED / NO CALL */}
        {answeredCall === null && !ringing && (
          <section className="m-auto flex flex-col items-center gap-3 px-6 text-center" aria-live="polite">
            <PhoneOff size={36} className="text-ink-3" aria-hidden="true" />
            <h1 className="font-display text-2xl text-ink">{error ? "Can’t reach swaad.ai" : "No call right now"}</h1>
            <p className="text-ink-2">
              {error ? error.message
                : current?.status === "SCHEDULED" ? "Calling again soon — keep this page open."
                : current?.status === "MISSED"
                  ? ((current.attempt ?? 1) < (current.max_attempts ?? 2)
                    ? "Call missed. The agent will try once more."
                    : "Call missed again. No more calls today; the family has been told.")
                : "Keep this page open. When the morning agent calls, the phone will ring here."}
            </p>
            {failure && <p role="alert" className="text-sm text-bad-soft">{failure}</p>}
          </section>
        )}

        {/* RINGING */}
        {ringing && current && (
          <section className="m-auto flex flex-col items-center gap-6 text-center" aria-live="assertive">
            <div className="animate-ring grid size-28 place-items-center rounded-full bg-cream/80 font-hindi text-4xl text-cream-ink" aria-hidden="true">
              स्वा
            </div>
            <div>
              <h1 className="font-display text-3xl text-ink">{cookName}</h1>
              <p className="text-ink-2">swaad.ai is calling…</p>
            </div>
            <div className="flex gap-10">
              <button type="button" onClick={() => void decline(current)} disabled={thinking} aria-label="Decline"
                className="grid size-16 place-items-center rounded-full bg-bad text-white disabled:opacity-60"><PhoneOff aria-hidden="true" /></button>
              <button type="button" onClick={() => answer(current)} disabled={thinking} aria-label="Answer"
                className="grid size-16 place-items-center rounded-full bg-ok text-white disabled:opacity-60"><Phone aria-hidden="true" /></button>
            </div>
            {failure && <p role="alert" className="text-sm text-bad-soft">{failure}</p>}
          </section>
        )}

        {/* IN CALL */}
        {inCall && (
          <section className="flex flex-1 flex-col gap-3">
            <div className="flex items-center gap-3 rounded-[26px] border border-line bg-surface px-3.5 py-3">
              <span className="grid size-12 place-items-center rounded-full bg-cream font-hindi text-lg text-cream-ink" aria-hidden="true">स्वा</span>
              <div className="min-w-0 flex-1">
                <h1 className="truncate font-display text-[22px] font-semibold leading-tight text-ink">Calling {cookName}</h1>
                <p className="text-sm text-ink-2">In call · {formatClock(seconds)}</p>
              </div>
              <span className="size-2.5 rounded-full bg-ok-soft" role="img" aria-label="Connected" />
            </div>

            <div className="flex max-h-48 flex-col gap-2 overflow-y-auto" role="log" aria-live="polite" aria-label="Call captions">
              {captions.map((c, i) => (
                <p key={i} lang="hi"
                  className={clsx("font-hindi rounded-[18px] px-3.5 py-2 text-[16px]",
                    c.who === "agent" ? "bg-inset text-ink" : "self-end bg-surface-strong text-ink-2")}>
                  {c.text}
                </p>
              ))}
              <div ref={captionEnd} />
            </div>

            {menus.length > 0 && <MenuChoices menus={menus} chosen={chosen} disabled={thinking} onPick={(i) => sendText(MENU_PICK_TEXT[i])} />}

            <p className="min-h-6 text-center font-hindi text-sm text-ink-2" aria-live="polite">
              {thinking ? "स्वाद सोच रही है…" : speech.interim}
            </p>
            {failure && <p role="alert" className="text-center text-sm text-bad-soft">{failure}</p>}
            {(!speech.supported || speech.micError) && (
              <p role="status" className="rounded-xl bg-amber/15 px-3 py-2 text-center text-sm text-amber">
                {speech.micError ?? "Voice needs Chrome. You can type instead."}
              </p>
            )}

            {typing && (
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); void sendText(draft); setDraft(""); }}>
                <input value={draft} onChange={(e) => setDraft(e.target.value)} lang="hi" autoFocus aria-label="Type your reply"
                  placeholder="यहाँ लिखें… (e.g. dal khatam ho gayi)"
                  className="min-h-12 flex-1 rounded-[16px] border border-line bg-inset px-4 font-hindi text-ink placeholder:text-ink-3" />
                <button type="submit" disabled={thinking || !draft.trim()}
                  className="min-h-12 rounded-[16px] bg-cream px-4 font-medium text-cream-ink disabled:opacity-50">Send</button>
              </form>
            )}

            <div className="mt-auto pt-2">
              <CallControls listening={speech.listening} micSupported={speech.supported} busy={thinking}
                onHangUp={hangUp} onMic={() => (speech.listening ? speech.stop() : speech.start())} onToggleType={() => setTyping((t) => !t)} />
              <p className="mt-3 text-center text-[12px] text-ink-3">
                <span lang="hi" className="font-hindi">बोलने के लिए दबाएँ</span> · Tap to talk, or tap a dish
              </p>
            </div>
          </section>
        )}

        {/* ENDED */}
        {answeredCall !== null && ended && (
          <section className="m-auto flex flex-col items-center gap-4 px-4 text-center" aria-live="polite">
            <h1 className="font-display text-3xl text-ink">Call ended</h1>
            {chosenMenu ? (
              <p lang="hi" className="font-hindi text-xl text-ink">
                आज: {chosenMenu.main.name_hi} + {chosenMenu.side.name_hi} + {chosenMenu.staple.name_hi}
              </p>
            ) : (
              <p className="text-ink-2">No dish chosen.</p>
            )}
            <button type="button" onClick={resetForNext} className="min-h-12 rounded-[18px] bg-cream px-6 text-lg font-medium text-cream-ink">
              Done
            </button>
          </section>
        )}
      </div>
    </div>
  );
}
