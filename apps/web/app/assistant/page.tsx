"use client";

import React, { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Send, Square, Volume2, VolumeX } from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { DataModeChip, SectionCard, StatusBadge } from "@/components/Badges";

type VoiceState = "idle" | "listening" | "processing" | "speaking";

interface Msg {
  role: "user" | "assistant";
  text: string;
  tools?: string[];
  engine?: string;
}

const LANG_OPTIONS = [
  { code: "en", label: "English", bcp47: "en-IN" },
  { code: "hi", label: "Hindi (हिन्दी)", bcp47: "hi-IN" },
  { code: "hinglish", label: "Hinglish", bcp47: "en-IN" },
  { code: "ta", label: "Tamil (தமிழ்)", bcp47: "ta-IN" },
  { code: "te", label: "Telugu (తెలుగు)", bcp47: "te-IN" },
  { code: "bn", label: "Bengali (বাংলা)", bcp47: "bn-IN" },
  { code: "mr", label: "Marathi (मराठी)", bcp47: "mr-IN" },
  { code: "fr", label: "French", bcp47: "fr-FR" },
  { code: "de", label: "German", bcp47: "de-DE" },
  { code: "es", label: "Spanish", bcp47: "es-ES" },
  { code: "ja", label: "Japanese", bcp47: "ja-JP" },
];

export default function AssistantPage() {
  const { journey, assessment, setToast } = useYatraStore();
  const [aiStatus, setAiStatus] = useState<any>(null);
  const [language, setLanguage] = useState("hi");
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [muted, setMuted] = useState(false);
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<Msg[]>([
    {
      role: "assistant",
      text: "Namaste! I am YatraSaathi. Ask me in English, Hindi, or Hinglish about your connection risk, OptionDecay, alternatives, weather, or a new itinerary.",
      engine: "SYSTEM_GREETING",
    },
  ]);
  const recognitionRef = useRef<any>(null);

  useEffect(() => {
    api.aiStatus().then(setAiStatus).catch(() => {});
    return () => {
      try {
        recognitionRef.current?.stop();
        if (typeof window !== "undefined") window.speechSynthesis?.cancel();
      } catch {
        // ignore cleanup
      }
    };
  }, []);

  const speak = (text: string) => {
    if (muted || typeof window === "undefined" || !("speechSynthesis" in window)) {
      setVoiceState("idle");
      return;
    }
    const clean = text.replace(/[*_`#]/g, "");
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(clean);
    const opt = LANG_OPTIONS.find((l) => l.code === language);
    utter.lang = opt?.bcp47 || "en-IN";
    utter.onstart = () => setVoiceState("speaking");
    utter.onend = () => setVoiceState("idle");
    utter.onerror = () => setVoiceState("idle");
    window.speechSynthesis.speak(utter);
  };

  const stopSpeech = () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setVoiceState("idle");
  };

  const sendMessage = async (msgText?: string) => {
    const text = (msgText ?? input).trim();
    if (!text) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", text }]);
    setVoiceState("processing");
    try {
      const res = await api.chat({
        message: text,
        journey_id: journey?.id,
        language,
        voice_mode: true,
      });
      setMessages((m) => [
        ...m,
        { role: "assistant", text: res.reply, tools: res.tools_called, engine: res.engine },
      ]);
      speak(res.reply);
    } catch (e: any) {
      setVoiceState("idle");
      setToast(e.message, "error");
    }
  };

  const startListening = () => {
    if (typeof window === "undefined") return;
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setToast("Browser Speech Recognition not supported here — please use text input.", "warn");
      return;
    }
    stopSpeech();
    const rec = new SR();
    const opt = LANG_OPTIONS.find((l) => l.code === language);
    rec.lang = opt?.bcp47 || "en-IN";
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    let finalText = "";
    const timeout = setTimeout(() => {
      try { rec.stop(); } catch {}
    }, 10000);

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
      setToast(`Microphone status: ${ev.error}. You can edit/type below.`, "warn");
    };
    rec.onend = () => {
      clearTimeout(timeout);
      setVoiceState("idle");
      if (finalText.trim()) {
        // Leave editable transcript in input so user can verify or press send
        setToast("Transcript captured — edit if needed and hit Send.", "info");
      }
    };
    recognitionRef.current = rec;
    rec.start();
  };

  const orbColor =
    voiceState === "listening"
      ? "from-glacier via-emerald-400 to-electric"
      : voiceState === "processing"
        ? "from-amberwarn via-orange-400 to-electric"
        : voiceState === "speaking"
          ? "from-electric via-frost to-glacier"
          : "from-ocean via-electric/60 to-glacier/70";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">YatraSaathi AI Travel Assistant</h1>
          <p className="text-xs text-slate-500 dark:text-mist/80">
            Grounded in the canonical decision engine via 17 allowlisted read-only tools. Supports real browser voice I/O.
          </p>
        </div>
        {aiStatus && <StatusBadge status={aiStatus.mode} />}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Animated Voice Orb & Context */}
        <div className="space-y-4 lg:col-span-4">
          <SectionCard>
            <div className="flex flex-col items-center py-4 text-center">
              <div
                className={`relative flex h-28 w-28 items-center justify-center rounded-full bg-gradient-to-br ${orbColor} shadow-xl ${
                  voiceState !== "idle" ? "animate-orb" : ""
                }`}
              >
                <div className="flex h-20 w-20 items-center justify-center rounded-full bg-navy/85 text-frostwhite">
                  {voiceState === "listening" ? (
                    <Mic className="h-8 w-8 text-glacier" />
                  ) : voiceState === "speaking" ? (
                    <Volume2 className="h-8 w-8 text-frost" />
                  ) : (
                    <span className="text-xs font-bold uppercase tracking-wider">{voiceState}</span>
                  )}
                </div>
              </div>
              <div className="mt-3 text-sm font-bold capitalize">State: {voiceState}</div>
              <p className="mt-1 text-[11px] text-slate-500 dark:text-mist/80">
                Browser speech recognition may require internet connectivity depending on your browser.
              </p>

              <div className="mt-4 flex flex-wrap justify-center gap-2">
                <button
                  onClick={voiceState === "listening" ? () => recognitionRef.current?.stop() : startListening}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-glacier px-4 py-2 text-xs font-bold text-navy hover:brightness-110"
                >
                  {voiceState === "listening" ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  {voiceState === "listening" ? "Stop Mic" : "Speak"}
                </button>
                {voiceState === "speaking" && (
                  <button
                    onClick={stopSpeech}
                    className="inline-flex items-center gap-1 rounded-xl border border-coralrisk/50 bg-coralrisk/15 px-3 py-2 text-xs font-bold text-coralrisk"
                  >
                    <Square className="h-3.5 w-3.5" /> Stop
                  </button>
                )}
                <button
                  onClick={() => setMuted(!muted)}
                  aria-label="Toggle mute"
                  className="rounded-xl border border-[var(--border)] p-2 hover:bg-white/5"
                >
                  {muted ? <VolumeX className="h-4 w-4 text-coralrisk" /> : <Volume2 className="h-4 w-4" />}
                </button>
              </div>

              <label className="mt-4 w-full text-left text-xs">
                Response & Voice Language
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
                >
                  {LANG_OPTIONS.map((l) => (
                    <option key={l.code} value={l.code}>{l.label}</option>
                  ))}
                </select>
              </label>
            </div>
          </SectionCard>

          {journey && assessment && (
            <SectionCard title="Active Journey Context" right={<DataModeChip mode={assessment.data_mode} />}>
              <div className="space-y-1.5 text-xs">
                <div className="font-bold">{journey.name}</div>
                <StatusBadge status={assessment.connection.status} />
                <div className="text-[11px] text-mist">{assessment.waitwise.headline}</div>
              </div>
            </SectionCard>
          )}
        </div>

        {/* Right: Chat Area */}
        <div className="flex flex-col lg:col-span-8">
          <SectionCard className="flex flex-1 flex-col min-h-[480px]">
            <div className="mb-3 flex flex-wrap gap-1.5">
              {[
                "Meri connecting train miss ho jayegi kya?",
                "Agar main 15 minute wait karun toh mere paas kaunse options bachenge?",
                "My flight is delayed. Can I still catch my connection?",
                "Draft a family update message.",
                "Plan a 3-day budget trip to Jaipur.",
              ].map((s) => (
                <button
                  key={s}
                  onClick={() => sendMessage(s)}
                  className="rounded-full border border-[var(--border)] bg-[var(--bg)] px-3 py-1 text-[11px] hover:border-glacier"
                >
                  {s}
                </button>
              ))}
            </div>

            <div className="flex-1 space-y-3 overflow-y-auto pr-1 max-h-[380px]">
              {messages.map((m, i) => (
                <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                      m.role === "user"
                        ? "bg-electric text-white"
                        : "border border-[var(--border)] bg-[var(--bg)]"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{m.text}</p>
                    {m.tools && m.tools.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {m.tools.map((t) => (
                          <span key={t} className="rounded bg-glacier/15 px-1.5 py-0.5 font-mono text-[10px] text-glacier">
                            tool:{t}
                          </span>
                        ))}
                      </div>
                    )}
                    {m.engine && m.role === "assistant" && (
                      <div className="mt-1 font-mono text-[9px] opacity-60">{m.engine}</div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-4 flex gap-2 border-t border-[var(--border)] pt-3">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendMessage()}
                placeholder="Type or speak your travel question (EN / HI / Hinglish)…"
                className="flex-1 rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-xs outline-none focus:border-glacier"
              />
              <button
                onClick={() => sendMessage()}
                disabled={voiceState === "processing"}
                className="inline-flex items-center gap-1.5 rounded-xl bg-glacier px-4 py-2.5 text-xs font-bold text-navy hover:brightness-110 disabled:opacity-50"
              >
                <Send className="h-4 w-4" /> Send
              </button>
            </div>
          </SectionCard>
        </div>
      </div>
    </div>
  );
}
