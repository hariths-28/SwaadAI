"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { getRecognitionCtor, pickHindiVoice, type SpeechRecognitionLike } from "@/lib/speech";

const subscribeNever = () => () => undefined;

/**
 * Browser speech for the cook's phone: hi-IN recognition (Chrome) and hi-IN synthesis.
 * `onFinal` receives each finished utterance.
 */
export function useSpeech(onFinal: (text: string) => void) {
  // Browser support is known on the client only; assume true for the server render.
  const supported = useSyncExternalStore(subscribeNever, () => getRecognitionCtor() !== null, () => true);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [micError, setMicError] = useState<string | null>(null);
  const recRef = useRef<SpeechRecognitionLike | null>(null);
  const onFinalRef = useRef(onFinal);

  useEffect(() => {
    onFinalRef.current = onFinal;
  });
  useEffect(() => () => recRef.current?.abort(), []);

  const stop = useCallback(() => recRef.current?.stop(), []);

  const start = useCallback(() => {
    const Ctor = getRecognitionCtor();
    if (!Ctor) return;
    window.speechSynthesis?.cancel();
    const rec = new Ctor();
    rec.lang = "hi-IN";
    rec.interimResults = true;
    rec.continuous = false;
    rec.onresult = (e) => {
      let finalText = "";
      let partial = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else partial += r[0].transcript;
      }
      setInterim(partial);
      if (finalText.trim()) onFinalRef.current(finalText.trim());
    };
    rec.onerror = (e) => {
      if (e.error !== "no-speech" && e.error !== "aborted") {
        setMicError(e.error === "not-allowed" ? "Microphone is blocked. Allow it, or type instead." : `Mic error: ${e.error}`);
      }
    };
    rec.onend = () => {
      setListening(false);
      setInterim("");
    };
    recRef.current = rec;
    setMicError(null);
    setListening(true);
    rec.start();
  }, []);

  const speak = useCallback((text: string) => {
    if (typeof window === "undefined" || !window.speechSynthesis || !text) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "hi-IN";
    const voice = pickHindiVoice(window.speechSynthesis.getVoices());
    if (voice) u.voice = voice;
    window.speechSynthesis.speak(u);
  }, []);

  return { supported, listening, interim, micError, start, stop, speak };
}
