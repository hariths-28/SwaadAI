// Minimal typings for the Web Speech API (not in lib.dom for all TS versions).
export interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: { transcript: string };
}
export interface SpeechRecognitionEventLike {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}
export interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((e: SpeechRecognitionEventLike) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type RecognitionCtor = new () => SpeechRecognitionLike;

export function getRecognitionCtor(): RecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

/** Prefer a hi-IN voice, then any Hindi voice. */
export function pickHindiVoice(voices: SpeechSynthesisVoice[]): SpeechSynthesisVoice | null {
  return voices.find((v) => v.lang === "hi-IN") ?? voices.find((v) => v.lang.toLowerCase().startsWith("hi")) ?? null;
}

/** What tapping menu card N sends to the Call agent (PRD §19.4). */
export const MENU_PICK_TEXT: Record<number, string> = {
  1: "पहला वाला",
  2: "दूसरा वाला",
  3: "तीसरा वाला",
};
