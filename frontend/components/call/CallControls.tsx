import clsx from "clsx";
import { Keyboard, Mic, PhoneOff, Square } from "lucide-react";

interface Props {
  listening: boolean;
  micSupported: boolean;
  busy: boolean;
  onHangUp: () => void;
  onMic: () => void;
  onToggleType: () => void;
}

export function CallControls({ listening, micSupported, busy, onHangUp, onMic, onToggleType }: Props) {
  return (
    <div className="flex items-center justify-center gap-7">
      <button
        type="button"
        onClick={onHangUp}
        aria-label="Hang up"
        className="grid size-14 place-items-center rounded-full bg-bad text-white transition-colors hover:bg-bad/90"
      >
        <PhoneOff size={22} aria-hidden="true" />
      </button>
      <button
        type="button"
        onClick={onMic}
        disabled={!micSupported || busy}
        aria-pressed={listening}
        aria-label={listening ? "Stop listening" : "Tap to talk"}
        className={clsx(
          "grid size-[76px] place-items-center rounded-full border-4 transition-colors disabled:opacity-40",
          listening ? "animate-ring border-cream bg-cream text-cream-ink" : "border-cream/40 bg-cream/85 text-cream-ink",
        )}
      >
        {listening ? <Square size={24} aria-hidden="true" /> : <Mic size={28} aria-hidden="true" />}
      </button>
      <button
        type="button"
        onClick={onToggleType}
        aria-label="Type instead"
        className="grid size-14 place-items-center rounded-full border border-line text-ink transition-colors hover:bg-surface-strong"
      >
        <Keyboard size={22} aria-hidden="true" />
      </button>
    </div>
  );
}
