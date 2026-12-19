"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowUp,
  AudioLines,
  Bot,
  Bus,
  Car,
  Check,
  Clock,
  CloudSun,
  Loader2,
  Mic,
  MicOff,
  Plane,
  Plus,
  Send,
  Sparkles,
  Square,
  Train,
  Volume2,
  VolumeX,
} from "lucide-react";
import { api, type ChatTurn } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { StatusBadge } from "@/components/Badges";

type VoiceState = "idle" | "listening" | "processing" | "speaking";

interface Msg {
  id: string;
  role: "user" | "assistant";
  text: string;
  plan?: PlanData | null;
  quickReplies?: string[];
  tools?: string[];
  engine?: string;
  agentEvidence?: any;
  streaming?: boolean;
}

interface PlanOption {
  mode: string;
  label: string;
  duration_label: string;
  fare_label: string;
  fare_typical: number;
  note: string;
  tags: string[];
  is_best: boolean;
  data_mode?: string;
}

interface PlanData {
  origin: { name: string };
  destination: { name: string };
  distance_km: number;
  options: PlanOption[];
  best_mode: string;
  best_label: string;
  weather?: { condition?: string; temperature_c?: number; data_mode?: string; observed_at?: string } | null;
  data_mode?: string;
}

const LANG_OPTIONS = [
  { code: "en", label: "English", bcp47: "en-IN", voice: "en-IN", sarvam: true },
  { code: "hinglish", label: "Hinglish", bcp47: "en-IN", voice: "hi-IN", sarvam: true },
  { code: "hi", label: "हिन्दी (Hindi)", bcp47: "hi-IN", voice: "hi-IN", sarvam: true },
  { code: "bn", label: "বাংলা (Bengali)", bcp47: "bn-IN", voice: "bn-IN", sarvam: true },
  { code: "mr", label: "मराठी (Marathi)", bcp47: "mr-IN", voice: "mr-IN", sarvam: true },
  { code: "ta", label: "தமிழ் (Tamil)", bcp47: "ta-IN", voice: "ta-IN", sarvam: true },
  { code: "te", label: "తెలుగు (Telugu)", bcp47: "te-IN", voice: "te-IN", sarvam: true },
  { code: "fr", label: "Français (French)", bcp47: "fr-FR", voice: "fr-FR", sarvam: false },
  { code: "de", label: "Deutsch (German)", bcp47: "de-DE", voice: "de-DE", sarvam: false },
  { code: "es", label: "Español (Spanish)", bcp47: "es-ES", voice: "es-ES", sarvam: false },
  { code: "ja", label: "日本語 (Japanese)", bcp47: "ja-JP", voice: "ja-JP", sarvam: false },
];

const STARTER_CHIPS: Record<string, string[]> = {
  en: ["Delhi to Lucknow — train or flight?", "Plan a 3-day Jaipur trip", "Cheapest option to Mumbai", "Check my connection risk"],
  hinglish: ["Delhi se Lucknow — train ya flight?", "Jaipur 3-day trip plan", "Mumbai ka sasta option", "Meri connection risk check karo"],
  hi: ["दिल्ली से लखनऊ — ट्रेन या फ्लाइट?", "जयपुर की 3-दिन यात्रा", "मुंबई का सबसे सस्ता विकल्प", "मेरा कनेक्शन रिस्क चेक करें"],
};

function uid(): string {
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

interface WavRecorder {
  stop: () => Blob;
  cancel: () => void;
}

function encodeWavBlob(chunks: Float32Array[], inputRate: number): Blob {
  const total = chunks.reduce((n, c) => n + c.length, 0);
  const merged = new Float32Array(total);
  let offset = 0;
  for (const c of chunks) {
    merged.set(c, offset);
    offset += c.length;
  }
  const targetRate = Math.min(inputRate, 16000);
  let samples = merged;
  if (inputRate > targetRate) {
    const ratio = inputRate / targetRate;
    const out = new Float32Array(Math.floor(merged.length / ratio));
    for (let i = 0; i < out.length; i++) {
      const start = Math.floor(i * ratio);
      const end = Math.min(merged.length, Math.floor((i + 1) * ratio));
      let sum = 0;
      for (let j = start; j < end; j++) sum += merged[j];
      out[i] = sum / Math.max(1, end - start);
    }
    samples = out;
  }
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const writeAscii = (at: number, text: string) => {
    for (let i = 0; i < text.length; i++) view.setUint8(at + i, text.charCodeAt(i));
  };
  writeAscii(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  writeAscii(8, "WAVE");
  writeAscii(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, targetRate, true);
  view.setUint32(28, targetRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeAscii(36, "data");
  view.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const sample = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(44 + i * 2, sample < 0 ? sample * 0x8000 : sample * 0x7fff, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}

async function startWavCapture(stream: MediaStream): Promise<WavRecorder> {
  const Ctx: typeof AudioContext = window.AudioContext || (window as any).webkitAudioContext;
  const ctx = new Ctx();
  await ctx.resume().catch(() => {});
  const source = ctx.createMediaStreamSource(stream);
  const processor = ctx.createScriptProcessor(4096, 1, 1);
  const chunks: Float32Array[] = [];
  const sampleRate = ctx.sampleRate;
  processor.onaudioprocess = (event) => {
    chunks.push(new Float32Array(event.inputBuffer.getChannelData(0)));
  };
  source.connect(processor);
  processor.connect(ctx.destination);
  const cleanup = () => {
    processor.onaudioprocess = null;
    try {
      processor.disconnect();
    } catch {}
    try {
      source.disconnect();
    } catch {}
    stream.getTracks().forEach((t) => t.stop());
    void ctx.close().catch(() => {});
  };
  return {
    stop: () => {
      cleanup();
      return encodeWavBlob(chunks, sampleRate);
    },
    cancel: cleanup,
  };
}

function greeting(lang: string): Msg {
  return {
    id: uid(),
    role: "assistant",
    text:
      "Namaste! I am **YatraSaathi**, your Sarvam AI travel assistant.\n\nAsk me anything about a journey. Try: “I want to go Delhi to Lucknow — which is better, train or flight?” I will ask your **price range**, compare **train vs flight** with live weather, and recommend the best option.",
    engine: "SYSTEM_GREETING",
    quickReplies: STARTER_CHIPS[lang] || STARTER_CHIPS.en,
  };
}

export default function AssistantPage() {
  const { journey, assessment, setToast } = useYatraStore();
  const [aiStatus, setAiStatus] = useState<any>(null);
  const [language, setLanguage] = useState("en");
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [muted, setMuted] = useState(false);
  const [femaleVoice, setFemaleVoice] = useState(false);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<Msg[]>(() => [greeting("en")]);
  const [quickReplies, setQuickReplies] = useState<string[]>(STARTER_CHIPS.en);

  const messagesRef = useRef<Msg[]>([]);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const recognitionRef = useRef<any>(null);
  const wavRecorderRef = useRef<WavRecorder | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const busyRef = useRef(false);
  const sendRef = useRef<(text?: string) => void>(() => {});
  const toggleMicRef = useRef<() => void>(() => {});
  const autoMicStartedRef = useRef(false);
  const sessionIdRef = useRef<string>(uid());

  const sarvamReady = Boolean(aiStatus?.sarvam?.configured);
  const activeLang = useMemo(() => LANG_OPTIONS.find((l) => l.code === language) || LANG_OPTIONS[0], [language]);

  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  useEffect(() => {
    api.aiStatus().then(setAiStatus).catch(() => {});
    return () => {
      try {
        recognitionRef.current?.stop();
      } catch {}
      try {
        wavRecorderRef.current?.cancel();
        wavRecorderRef.current = null;
      } catch {}
      if (typeof window !== "undefined") {
        try {
          window.speechSynthesis?.cancel();
        } catch {}
      }
      try {
        audioRef.current?.pause();
      } catch {}
      try {
        abortRef.current?.abort();
      } catch {}
    };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  const orbColor =
    voiceState === "listening"
      ? "from-glacier via-emerald-400 to-electric"
      : voiceState === "processing"
        ? "from-amberwarn via-orange-400 to-electric"
        : voiceState === "speaking"
          ? "from-electric via-frost to-glacier"
          : "from-ocean via-electric/70 to-glacier/80";

  const ringColor =
    voiceState === "listening"
      ? "border-glacier/50"
      : voiceState === "processing"
        ? "border-amberwarn/50"
        : "border-electric/45";

  const stateLabel =
    voiceState === "listening"
      ? "Listening… tap the mic again to stop."
      : voiceState === "processing"
        ? "Thinking…"
        : voiceState === "speaking"
          ? "Speaking… tap stop to mute."
          : "Tap the mic and speak, or type below.";

  const stopSpeech = () => {
    if (typeof window !== "undefined") {
      try {
        window.speechSynthesis?.cancel();
      } catch {}
    }
    if (audioRef.current) {
      try {
        audioRef.current.pause();
      } catch {}
      audioRef.current = null;
    }
    setVoiceState((s) => (s === "speaking" ? "idle" : s));
  };

  const browserSpeak = (clean: string) => {
    if (muted || typeof window === "undefined" || !("speechSynthesis" in window)) {
      setVoiceState("idle");
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(clean);
      utter.lang = activeLang.bcp47 || "en-IN";
      utter.rate = 1.02;
      utter.onstart = () => setVoiceState("speaking");
      utter.onend = () => setVoiceState("idle");
      utter.onerror = () => setVoiceState("idle");
      window.speechSynthesis.speak(utter);
    } catch {
      setVoiceState("idle");
    }
  };

  const speak = async (text: string) => {
    if (muted || typeof window === "undefined") {
      setVoiceState("idle");
      return;
    }
    const clean = text.replace(/[*_`#]/g, "");
    if (!clean.trim()) {
      setVoiceState("idle");
      return;
    }
    if (sarvamReady && activeLang.sarvam && typeof Audio !== "undefined") {
      setVoiceState("speaking");
      try {
        const res = await api.voiceTTS({ text: clean, language, speaker: femaleVoice ? "shreya" : undefined });
        const audio = new Audio(`data:${res.mime};base64,${res.audio_base64}`);
        audioRef.current = audio;
        audio.onended = () => {
          audioRef.current = null;
          setVoiceState("idle");
        };
        audio.onerror = () => {
          audioRef.current = null;
          setVoiceState("idle");
          browserSpeak(clean);
        };
        await audio.play();
        return;
      } catch {
        // fall through to browser speech
      }
    }
    browserSpeak(clean);
  };

  const cancelListening = () => {
    try {
      recognitionRef.current?.stop();
    } catch {}
    try {
      wavRecorderRef.current?.cancel();
    } catch {}
    wavRecorderRef.current = null;
  };

  const stopListening = () => {
    try {
      recognitionRef.current?.stop();
    } catch {}
    const recorder = wavRecorderRef.current;
    wavRecorderRef.current = null;
    if (!recorder) {
      setVoiceState("idle");
      return;
    }
    const wav = recorder.stop();
    if (wav.size <= 44) {
      setVoiceState("idle");
      setToast("No speech detected — please try again.", "warn");
      return;
    }
    setVoiceState("processing");
    (async () => {
      try {
        const res = await api.voiceSTT(wav, "unknown");
        const transcript = (res.transcript || "").trim();
        if (transcript) {
          const detected = (res.language_code || "").split("-")[0].toLowerCase();
          if (detected && LANG_OPTIONS.some((l) => l.code === detected) && detected !== language) {
            setLanguage(detected);
            setToast(`Detected language: ${LANG_OPTIONS.find((l) => l.code === detected)?.label || detected}`, "info");
          }
          setInput(transcript);
          sendRef.current(transcript);
        } else {
          setVoiceState("idle");
          setToast("No speech detected — please try again.", "warn");
        }
      } catch (e: any) {
        setVoiceState("idle");
        setToast(e.message || "Speech-to-text failed.", "error");
      }
    })();
  };

  const startBrowserListening = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setToast("Voice input is not supported in this browser. Please type your question.", "warn");
      return;
    }
    stopSpeech();
    const rec = new SR();
    rec.lang = activeLang.bcp47 || "en-IN";
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    let finalText = "";
    const timeout = setTimeout(() => {
      try {
        rec.stop();
      } catch {}
    }, 12000);
    rec.onstart = () => setVoiceState("listening");
    rec.onresult = (event: any) => {
      const transcript = Array.from(event.results)
        .map((r: any) => r[0].transcript)
        .join("");
      finalText = transcript;
      setInput(transcript);
    };
    rec.onerror = (ev: any) => {
      clearTimeout(timeout);
      setVoiceState("idle");
      setToast(`Microphone status: ${ev.error}. You can type your question instead.`, "warn");
    };
    rec.onend = () => {
      clearTimeout(timeout);
      setVoiceState("idle");
      if (finalText.trim()) {
        sendRef.current(finalText.trim());
      }
    };
    recognitionRef.current = rec;
    rec.start();
  };

  const startSarvamRecording = async (): Promise<"started" | "denied" | "unavailable"> => {
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) return "unavailable";
    let stream: MediaStream | null = null;
    try {
      stopSpeech();
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      wavRecorderRef.current = await startWavCapture(stream);
      setVoiceState("listening");
      return "started";
    } catch (e: any) {
      stream?.getTracks().forEach((t) => t.stop());
      return e?.name === "NotAllowedError" || e?.name === "SecurityError" ? "denied" : "unavailable";
    }
  };

  const toggleMic = async () => {
    if (voiceState === "listening") {
      stopListening();
      return;
    }
    if (busyRef.current) return;
    stopSpeech();
    if (sarvamReady && activeLang.sarvam) {
      const result = await startSarvamRecording();
      if (result === "started") return;
      if (result === "denied") {
        setVoiceState("idle");
        setToast("Microphone permission is blocked. Allow microphone access in your browser and try again.", "warn");
        return;
      }
    }
    startBrowserListening();
  };

  toggleMicRef.current = toggleMic;

  useEffect(() => {
    if (autoMicStartedRef.current || !aiStatus) return;
    let shouldStart = false;
    try {
      shouldStart = sessionStorage.getItem("yatraiq_autostart_mic") === "1";
      if (shouldStart) sessionStorage.removeItem("yatraiq_autostart_mic");
    } catch {}
    if (!shouldStart) return;
    autoMicStartedRef.current = true;
    const timer = setTimeout(() => toggleMicRef.current(), 350);
    return () => clearTimeout(timer);
  }, [aiStatus]);

  const stopGenerating = () => {
    try {
      abortRef.current?.abort();
    } catch {}
  };

  const sendMessage = async (msgText?: string) => {
    const text = (msgText ?? input).trim();
    if (!text || busyRef.current) return;
    stopSpeech();
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
    const history: ChatTurn[] = messagesRef.current
      .filter((m) => m.text.trim().length > 0)
      .slice(-10)
      .map((m) => ({ role: m.role, content: m.text }));
    const userMsg: Msg = { id: uid(), role: "user", text };
    const assistantId = uid();
    const placeholder: Msg = { id: assistantId, role: "assistant", text: "", streaming: true };
    setMessages((prev) => [...prev, userMsg, placeholder]);
    setQuickReplies([]);
    busyRef.current = true;
    setBusy(true);
    setVoiceState("processing");

    const controller = new AbortController();
    abortRef.current = controller;
    let accumulated = "";
    let meta: any = null;
    try {
      await api.chatStream(
        {
          message: text,
          journey_id: journey?.id,
          language,
          session_id: sessionIdRef.current,
          history,
        },
        {
          onMeta: (m) => {
            meta = m;
            setMessages((prev) =>
              prev.map((msg) =>
                msg.id === assistantId
                  ? {
                      ...msg,
                      plan: m.plan || null,
                      tools: m.tools_called || [],
                      engine: m.engine,
                      agentEvidence: m.agent_evidence || null,
                      quickReplies: m.quick_replies || [],
                    }
                  : msg
              )
            );
          },
          onToken: (chunk) => {
            accumulated += chunk;
            setMessages((prev) => prev.map((msg) => (msg.id === assistantId ? { ...msg, text: accumulated } : msg)));
          },
        },
        controller.signal
      );
      const cleanReply = accumulated.trim();
      setMessages((prev) =>
        prev.map((msg) => (msg.id === assistantId ? { ...msg, streaming: false, text: cleanReply || msg.text } : msg))
      );
      setQuickReplies(meta?.quick_replies || []);
      if (cleanReply) {
        speak(cleanReply);
      } else {
        setVoiceState("idle");
      }
    } catch (e: any) {
      const aborted = e?.name === "AbortError";
      setMessages((prev) =>
        prev.map((msg) =>
          msg.id === assistantId
            ? {
                ...msg,
                streaming: false,
                text: aborted
                  ? accumulated || "Stopped."
                  : msg.text ||
                    `I could not reach the assistant service. ${e?.message || "Please check the backend and try again."}`,
              }
            : msg
        )
      );
      setVoiceState("idle");
      if (!aborted) setToast(e?.message || "Chat request failed", "error");
    } finally {
      busyRef.current = false;
      setBusy(false);
      abortRef.current = null;
      textareaRef.current?.focus();
    }
  };
  sendRef.current = sendMessage;

  const newChat = () => {
    try {
      abortRef.current?.abort();
    } catch {}
    stopSpeech();
    cancelListening();
    setVoiceState("idle");
    busyRef.current = false;
    setBusy(false);
    sessionIdRef.current = uid();
    const fresh = [greeting(language)];
    setMessages(fresh);
    messagesRef.current = fresh;
    setQuickReplies(STARTER_CHIPS[language] || STARTER_CHIPS.en);
    setInput("");
  };

  const onTextareaChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    const el = e.target;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 128)}px`;
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (!busy) sendMessage();
    }
  };

  const showStarters = messages.length <= 1 && quickReplies.length > 0;

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="relative overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm sm:p-6">
        <div className="hero-mist pointer-events-none absolute inset-0 opacity-70" />
        <div className="relative flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-glacier via-electric to-frost text-navy shadow-lg">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-extrabold tracking-tight sm:text-2xl">Sarvam AI Voice Travel Assistant</h1>
                <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide ${sarvamReady ? "border-glacier/50 bg-glacier/15 text-teal-700 dark:text-glacier" : "border-amberwarn/40 bg-amberwarn/10 text-amber-700 dark:text-amberwarn"}`}>
                  <span className={`h-1.5 w-1.5 rounded-full ${sarvamReady ? "animate-pulse bg-glacier" : "bg-amberwarn"}`} />
                  {sarvamReady ? "Sarvam AI live" : "Local planner · add Sarvam key for AI voice"}
                </span>
              </div>
              <p className="mt-0.5 max-w-2xl text-xs text-slate-500 dark:text-mist/80">
                Ask anything in your language. I ask your price range, compare train vs flight, and reply in real time with voice.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="hidden items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--bg)] px-2.5 py-1 text-[10px] font-semibold text-slate-500 dark:text-mist/80 sm:inline-flex">
              <AudioLines className="h-3 w-3 text-glacier" /> Real-time streaming
            </span>
            <button
              onClick={newChat}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs font-bold transition hover:border-glacier/60 hover:text-glacier"
            >
              <Plus className="h-4 w-4" /> New chat
            </button>
          </div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left: Voice + controls */}
        <div className="space-y-4 lg:col-span-4 xl:col-span-3">
          <div className="card-surface relative overflow-hidden rounded-3xl p-5">
            <div className="pointer-events-none absolute -right-16 -top-16 h-40 w-40 rounded-full bg-glacier/10 blur-2xl" />
            <div className="flex flex-col items-center text-center">
              <div className="relative flex h-36 w-36 items-center justify-center">
                {(voiceState === "listening" || voiceState === "processing" || voiceState === "speaking") && (
                  <>
                    <span className={`orb-ring absolute inset-0 rounded-full border-2 ${ringColor}`} />
                    <span className={`orb-ring orb-ring-delay-1 absolute inset-0 rounded-full border-2 ${ringColor}`} />
                    <span className={`orb-ring orb-ring-delay-2 absolute inset-0 rounded-full border-2 ${ringColor}`} />
                  </>
                )}
                <button
                  onClick={toggleMic}
                  aria-label={voiceState === "listening" ? "Stop microphone" : "Start voice input"}
                  className={`relative flex h-24 w-24 items-center justify-center rounded-full bg-gradient-to-br ${orbColor} shadow-xl transition-all duration-300 hover:scale-105 active:scale-95 ${voiceState !== "idle" ? "animate-orb" : ""}`}
                >
                  <span className="flex h-16 w-16 items-center justify-center rounded-full bg-navy/85">
                    {voiceState === "listening" ? (
                      <Mic className="h-7 w-7 text-glacier" />
                    ) : voiceState === "processing" ? (
                      <Loader2 className="h-7 w-7 animate-spin text-amberwarn" />
                    ) : voiceState === "speaking" ? (
                      <Volume2 className="h-7 w-7 text-frost" />
                    ) : (
                      <Mic className="h-7 w-7 text-frostwhite" />
                    )}
                  </span>
                </button>
              </div>
              {(voiceState === "listening" || voiceState === "speaking") && <WaveBars active={voiceState === "speaking"} />}

              <div className="mt-2 flex items-center gap-1.5 text-xs font-bold capitalize">
                <span className={`h-1.5 w-1.5 rounded-full ${voiceState === "idle" ? "bg-slate-400" : voiceState === "listening" ? "animate-pulse bg-glacier" : voiceState === "processing" ? "animate-pulse bg-amberwarn" : "animate-pulse bg-electric"}`} />
                {voiceState === "idle" ? "Ready" : voiceState}
              </div>
              <p className="mt-1 min-h-[28px] text-[11px] leading-relaxed text-slate-500 dark:text-mist/80">{stateLabel}</p>

              <div className="mt-3 flex flex-wrap justify-center gap-2">
                <button
                  onClick={toggleMic}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold transition ${voiceState === "listening" ? "bg-coralrisk text-white hover:brightness-110" : "bg-glacier text-navy hover:brightness-110"}`}
                >
                  {voiceState === "listening" ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  {voiceState === "listening" ? "Stop mic" : "Speak"}
                </button>
                {voiceState === "speaking" && (
                  <button onClick={stopSpeech} className="inline-flex items-center gap-1 rounded-xl border border-coralrisk/50 bg-coralrisk/15 px-3 py-2 text-xs font-bold text-coralrisk">
                    <Square className="h-3.5 w-3.5" /> Stop
                  </button>
                )}
                <button
                  onClick={() => setMuted((m) => { const next = !m; if (next) stopSpeech(); return next; })}
                  aria-label="Toggle mute"
                  className="rounded-xl border border-[var(--border)] p-2 transition hover:bg-white/5"
                >
                  {muted ? <VolumeX className="h-4 w-4 text-coralrisk" /> : <Volume2 className="h-4 w-4" />}
                </button>
              </div>

              <label className="mt-3 flex w-full items-center justify-between gap-2 text-left text-[11px] font-semibold text-slate-500 dark:text-mist/80">
                Voice gender
                <select
                  value={femaleVoice ? "female" : "male"}
                  onChange={(e) => setFemaleVoice(e.target.value === "female")}
                  className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-xs outline-none focus:border-glacier"
                >
                  <option value="male">Male (Shubh)</option>
                  <option value="female">Female (Shreya)</option>
                </select>
              </label>

              <label className="mt-4 w-full text-left text-[11px] font-semibold text-slate-500 dark:text-mist/80">
                Response &amp; voice language
                <select
                  value={language}
                  onChange={(e) => {
                    const next = e.target.value;
                    setLanguage(next);
                    if (messages.length <= 1) {
                      const fresh = [greeting(next)];
                      setMessages(fresh);
                      messagesRef.current = fresh;
                      setQuickReplies(STARTER_CHIPS[next] || STARTER_CHIPS.en);
                    }
                  }}
                  className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs outline-none focus:border-glacier"
                >
                  {LANG_OPTIONS.map((l) => (
                    <option key={l.code} value={l.code}>{l.label}</option>
                  ))}
                </select>
              </label>

              <p className="mt-3 text-left text-[10px] leading-relaxed text-slate-500 dark:text-mist/70">
                {sarvamReady
                  ? "Voice uses Sarvam AI speech-to-text (Saaras) and text-to-speech (Bulbul)."
                  : "Set SARVAM_API_KEY in the backend to turn on Sarvam AI chat and voice. Browser voice is used for now."}
              </p>
            </div>
          </div>

          {journey && assessment && (
            <div className="card-surface rounded-3xl p-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-xs font-bold">
                  <Bot className="h-4 w-4 text-glacier" /> Active journey
                </div>
                <StatusBadge status={assessment.connection.status} />
              </div>
              <div className="mt-2 text-xs font-semibold">{journey.name}</div>
              <div className="mt-1 text-[11px] leading-relaxed text-slate-500 dark:text-mist/80">{assessment.waitwise.headline}</div>
              <button
                onClick={() => sendMessage("What should I do now?")}
                disabled={busy}
                className="mt-3 w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 text-[11px] font-bold transition hover:border-glacier/60 hover:text-glacier disabled:opacity-50"
              >
                Ask about this journey
              </button>
            </div>
          )}

          <div className="card-surface rounded-3xl p-4">
            <div className="text-xs font-bold">Good to know</div>
            <ul className="mt-2 space-y-1.5 text-[11px] leading-relaxed text-slate-500 dark:text-mist/80">
              <li>• Say “Delhi to Lucknow, train or flight”. I ask your price range, then compare options.</li>
              <li>• Fares and times are ESTIMATED. Weather is live from Open-Meteo.</li>
              <li>• I never book tickets or invent live fares.</li>
            </ul>
          </div>
        </div>

        {/* Right: Chat thread */}
        <div className="lg:col-span-8 xl:col-span-9">
          <div className="card-surface flex flex-col rounded-3xl p-3 sm:p-5">
            <div
              className="chat-scroll flex max-h-[58vh] min-h-[400px] flex-1 flex-col gap-4 overflow-y-auto px-1 pb-2 pr-2"
            >
              {messages.map((m) => (
                <div key={m.id} className={`flex animate-fade-up gap-2.5 ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                  {m.role === "assistant" && (
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-glacier via-electric to-frost text-navy shadow">
                      <Sparkles className="h-4 w-4" />
                    </div>
                  )}
                  <div className={`min-w-0 ${m.role === "user" ? "max-w-[85%] sm:max-w-[70%]" : "max-w-[92%] flex-1"}`}>
                    {m.role === "user" ? (
                      <div className="rounded-2xl rounded-tr-md bg-gradient-to-br from-electric to-[#3b76e8] px-4 py-2.5 text-sm leading-relaxed text-white shadow-md">
                        <p className="whitespace-pre-wrap">{m.text}</p>
                      </div>
                    ) : (
                      <div className="rounded-2xl rounded-tl-md border border-[var(--border)] bg-[var(--bg)] px-4 py-3 shadow-sm">
                        {m.streaming && !m.text ? (
                          <TypingDots />
                        ) : (
                          <>
                            <RichText text={m.text} />
                            {m.streaming && (
                              <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-pulse rounded-sm bg-glacier" />
                            )}
                          </>
                        )}

                        {m.plan && m.plan.options && m.plan.options.length > 0 && (
                          <PlanCards plan={m.plan} />
                        )}

                        {m.role === "assistant" && !m.streaming && m.text && (
                          <div className="mt-2.5 flex flex-wrap items-center gap-2 border-t border-[var(--border)]/70 pt-2">
                            <button
                              onClick={() => speak(m.text)}
                              className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2 py-1 text-[10px] font-semibold text-slate-500 transition hover:border-glacier/60 hover:text-glacier dark:text-mist/80"
                            >
                              <Volume2 className="h-3 w-3" /> Listen
                            </button>
                            {m.tools && m.tools.length > 0 && m.tools.map((t) => (
                              <span key={t} className="rounded-md bg-glacier/10 px-1.5 py-0.5 font-mono text-[9px] text-teal-700 dark:text-glacier">
                                {t}
                              </span>
                            ))}
                            {m.engine && <span className="ml-auto font-mono text-[9px] opacity-55">{m.engine}</span>}
                          </div>
                        )}
                        {m.role === "assistant" && !m.streaming && m.agentEvidence && (
                          <details className="mt-1.5 rounded-lg border border-[var(--border)] bg-[var(--bg)] p-2 text-[10px] text-mist">
                            <summary className="cursor-pointer font-bold">Agent evidence panel</summary>
                            <div className="mt-1.5 space-y-0.5">
                              <div>Agent mode: <span className="font-mono">{m.agentEvidence.agent_mode}</span></div>
                              <div>Provider/model: <span className="font-mono">{m.agentEvidence.provider} · {m.agentEvidence.model}</span></div>
                              <div>Tools executed: <span className="font-mono">{(m.agentEvidence.tools_executed || []).join(", ") || "none"}</span></div>
                              <div>Data freshness: <span className="font-mono">{m.agentEvidence.data_freshness || "n/a"}</span></div>
                              {m.agentEvidence.recommendation_explanation && <div>Why: {m.agentEvidence.recommendation_explanation}</div>}
                              {m.agentEvidence.elapsed_ms != null && <div>Elapsed: <span className="font-mono">{m.agentEvidence.elapsed_ms} ms</span></div>}
                            </div>
                          </details>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              <div ref={bottomRef} />
            </div>

            {showStarters && (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {quickReplies.map((s) => (
                  <button
                    key={s}
                    onClick={() => sendMessage(s)}
                    className="animate-fade-up rounded-full border border-[var(--border)] bg-[var(--bg)] px-3 py-1.5 text-[11px] font-medium transition hover:-translate-y-0.5 hover:border-glacier/70 hover:text-glacier"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}

            {!showStarters && !busy && quickReplies.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1.5 border-t border-[var(--border)]/70 pt-3">
                {quickReplies.map((s) => (
                  <button
                    key={s}
                    onClick={() => sendMessage(s)}
                    className="animate-fade-up rounded-full border border-glacier/40 bg-glacier/10 px-3 py-1.5 text-[11px] font-semibold text-teal-700 transition hover:-translate-y-0.5 hover:bg-glacier/20 dark:text-glacier"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}

            <div className="mt-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-2 shadow-sm transition-all focus-within:border-glacier/70 focus-within:shadow-[0_0_0_3px_rgba(86,199,197,0.12)]">
              <textarea
                ref={textareaRef}
                value={input}
                onChange={onTextareaChange}
                onKeyDown={onKeyDown}
                rows={1}
                placeholder="Ask anything — e.g. I want to go Delhi to Lucknow, train or flight?"
                className="max-h-32 w-full resize-none bg-transparent px-2 py-1.5 text-sm outline-none placeholder:text-slate-400 dark:placeholder:text-mist/50"
              />
              <div className="flex items-center justify-between gap-2 px-1 pt-1">
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={toggleMic}
                    aria-label={voiceState === "listening" ? "Stop microphone" : "Voice input"}
                    className={`inline-flex h-8 w-8 items-center justify-center rounded-xl border transition ${
                      voiceState === "listening"
                        ? "border-glacier/70 bg-glacier/20 text-glacier pulse-glow"
                        : "border-[var(--border)] hover:border-glacier/60 hover:text-glacier"
                    }`}
                  >
                    {voiceState === "listening" ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  </button>
                  <button
                    onClick={() => {
                      setMuted((m) => {
                        const next = !m;
                        if (next) stopSpeech();
                        return next;
                      });
                    }}
                    aria-label="Toggle voice replies"
                    className="inline-flex h-8 w-8 items-center justify-center rounded-xl border border-[var(--border)] transition hover:border-glacier/60"
                  >
                    {muted ? <VolumeX className="h-4 w-4 text-coralrisk" /> : <Volume2 className="h-4 w-4" />}
                  </button>
                  {voiceState === "speaking" && (
                    <button onClick={stopSpeech} className="inline-flex items-center gap-1 rounded-xl border border-coralrisk/50 bg-coralrisk/15 px-2.5 py-1.5 text-[11px] font-bold text-coralrisk">
                      <Square className="h-3 w-3" /> Stop voice
                    </button>
                  )}
                  <span className="hidden text-[10px] text-slate-500 dark:text-mist/70 sm:inline">
                    Enter to send · Shift+Enter for a new line
                  </span>
                </div>
                {busy ? (
                  <button
                    onClick={stopGenerating}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-coralrisk/50 bg-coralrisk/15 px-3.5 py-2 text-xs font-bold text-coralrisk transition hover:bg-coralrisk/25"
                  >
                    <Square className="h-3.5 w-3.5" /> Stop
                  </button>
                ) : (
                  <button
                    onClick={() => sendMessage()}
                    disabled={!input.trim()}
                    aria-label="Send message"
                    className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-glacier to-electric text-navy shadow transition hover:brightness-110 active:scale-95 disabled:opacity-40"
                  >
                    <ArrowUp className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function TypingDots() {
  return (
    <span className="inline-flex items-center gap-1 py-1" aria-label="Assistant is typing">
      <span className="typing-dot h-2 w-2 rounded-full bg-glacier" />
      <span className="typing-dot typing-dot-1 h-2 w-2 rounded-full bg-electric" />
      <span className="typing-dot typing-dot-2 h-2 w-2 rounded-full bg-frost" />
      <span className="ml-1.5 text-xs text-slate-500 dark:text-mist/80">Thinking…</span>
    </span>
  );
}

function WaveBars({ active }: { active: boolean }) {
  return (
    <div className="mt-2 flex h-6 items-center gap-1" aria-hidden="true">
      {[0, 1, 2, 3, 4, 5, 6].map((i) => (
        <span
          key={i}
          className={`wave-bar w-1 rounded-full bg-gradient-to-t from-electric to-glacier ${active ? "opacity-100" : "opacity-60"}`}
          style={{ animationDelay: `${i * 90}ms` }}
        />
      ))}
    </div>
  );
}

function modeIcon(mode: string) {
  const m = (mode || "").toLowerCase();
  if (m.includes("train")) return <Train className="h-4 w-4" />;
  if (m.includes("flight") || m.includes("plane") || m.includes("air")) return <Plane className="h-4 w-4" />;
  if (m.includes("bus")) return <Bus className="h-4 w-4" />;
  return <Car className="h-4 w-4" />;
}

function PlanCards({ plan }: { plan: PlanData }) {
  return (
    <div className="mt-3 space-y-2.5">
      <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500 dark:text-mist/80">
        <span className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5 font-semibold">
          <Clock className="h-3 w-3 text-glacier" /> {plan.origin?.name} → {plan.destination?.name}
        </span>
        <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5">
          ~{Math.round(plan.distance_km)} km
        </span>
        {plan.weather && (
          <span className="inline-flex items-center gap-1 rounded-full border border-glacier/40 bg-glacier/10 px-2 py-0.5 font-semibold text-teal-700 dark:text-glacier">
            <CloudSun className="h-3 w-3" />
            {plan.weather.condition || "Weather"}
            {typeof plan.weather.temperature_c === "number" ? ` · ${plan.weather.temperature_c}°C` : ""}
          </span>
        )}
        <span className="rounded-md bg-amberwarn/15 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wide text-amber-700 dark:text-amberwarn">
          ESTIMATED · per person
        </span>
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        {plan.options.map((opt) => {
          const best = opt.is_best || (opt.tags || []).includes("best");
          return (
            <div
              key={opt.mode}
              className={`animate-fade-up rounded-2xl border p-3 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md ${
                best
                  ? "border-glacier/70 bg-gradient-to-br from-glacier/15 via-transparent to-electric/10 shadow-sm ring-1 ring-glacier/30"
                  : "border-[var(--border)] bg-[var(--surface)]"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    className={`flex h-8 w-8 items-center justify-center rounded-xl ${
                      best ? "bg-glacier text-navy" : "bg-[var(--bg)] text-glacier"
                    }`}
                  >
                    {modeIcon(opt.mode)}
                  </span>
                  <div>
                    <div className="text-sm font-extrabold">{opt.label}</div>
                    <div className="text-[10px] text-slate-500 dark:text-mist/80">{opt.duration_label}</div>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-sm font-extrabold text-teal-700 dark:text-glacier">{opt.fare_label}</div>
                  <div className="text-[9px] uppercase tracking-wide opacity-60">est. per person</div>
                </div>
              </div>
              <div className="mt-2 flex flex-wrap gap-1">
                {(opt.tags || []).map((tag) => (
                  <span
                    key={tag}
                    className={`inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wide ${
                      tag === "best"
                        ? "bg-glacier/25 text-teal-800 dark:text-glacier"
                        : tag === "cheapest"
                          ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                          : "bg-electric/15 text-blue-700 dark:text-frost"
                    }`}
                  >
                    {tag === "best" && <Check className="h-2.5 w-2.5" />}
                    {tag}
                  </span>
                ))}
              </div>
              {opt.note && <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500 dark:text-mist/80">{opt.note}</p>}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function inlineFormat(line: string): React.ReactNode[] {
  const parts = line.split(/(\*\*[^*]+\*\*)/g).filter((p) => p.length > 0);
  return parts.map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={i} className="font-bold">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <React.Fragment key={i}>{part}</React.Fragment>
    )
  );
}

function RichText({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}/).filter((b) => b.trim().length > 0);
  return (
    <div className="space-y-2 text-sm leading-relaxed">
      {blocks.map((block, bi) => {
        const lines = block.split("\n");
        const isList = lines.every((l) => /^\s*[-•*]\s+/.test(l));
        if (isList) {
          return (
            <ul key={bi} className="space-y-1.5">
              {lines.map((line, li) => (
                <li key={li} className="flex gap-2">
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-glacier" />
                  <span>{inlineFormat(line.replace(/^\s*[-•*]\s+/, ""))}</span>
                </li>
              ))}
            </ul>
          );
        }
        return (
          <p key={bi} className="whitespace-pre-wrap">
            {lines.map((line, li) => (
              <React.Fragment key={li}>
                {li > 0 && <br />}
                {inlineFormat(line)}
              </React.Fragment>
            ))}
          </p>
        );
      })}
    </div>
  );
}
