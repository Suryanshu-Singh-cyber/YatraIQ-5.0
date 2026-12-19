"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Bus,
  Car,
  CloudSun,
  Compass,
  Plane,
  Sparkles,
  TrainFront,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import type { Destination } from "@/lib/types";
import { DataModeChip } from "@/components/Badges";
import { DestinationCard } from "@/components/DestinationCard";
import { Reveal, SectionHead } from "@/components/ui/Premium";

const MODES = [
  { id: "train", label: "Train", icon: TrainFront },
  { id: "flight", label: "Flight", icon: Plane },
  { id: "bus", label: "Bus", icon: Bus },
  { id: "car", label: "Car", icon: Car },
];

export default function LandingPage() {
  const router = useRouter();
  const { setActiveJourneyId, setToast } = useYatraStore();
  const [origin, setOrigin] = useState("Delhi");
  const [destination, setDestination] = useState("Lucknow");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [passengers, setPassengers] = useState(1);
  const [mode, setMode] = useState("train");
  const [budget, setBudget] = useState<string>("");
  const [comparing, setComparing] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [featured, setFeatured] = useState<Destination[]>([]);

  useEffect(() => {
    api
      .destinations()
      .then((d) => setFeatured((d.destinations || []).slice(0, 6)))
      .catch(() => {});
  }, []);

  const launchDemo = async (id: string, target = "/command") => {
    await setActiveJourneyId(id);
    setToast("Loaded deterministic demo journey.", "info");
    router.push(target);
  };

  const compare = async () => {
    if (!origin.trim() || !destination.trim()) {
      setToast("Enter both origin and destination.", "warn");
      return;
    }
    setComparing(true);
    try {
      const res = await api.compareTrip(origin.trim(), destination.trim(), {
        budget: budget ? Number(budget) : undefined,
        mode,
        language: "en",
        travel_date: date || undefined,
        passengers: Math.max(1, Number(passengers) || 1),
      });
      setResult(res);
    } catch (e: any) {
      setToast(e.message || "Comparison failed", "error");
    } finally {
      setComparing(false);
    }
  };

  const plan = result?.plan;
  const weather = plan?.weather;

  return (
    <div className="space-y-14">
      <section className="relative overflow-hidden rounded-[2rem] border border-white/10 bg-navy text-frostwhite shadow-2xl">
        <img
          src="/images/hero.jpg"
          alt="Himalayan journey"
          className="absolute inset-0 h-full w-full object-cover opacity-60"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-navy/95 via-navy/75 to-navy/30" />
        <div className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-glacier/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-electric/20 blur-3xl" />

        <div className="relative grid gap-10 px-6 py-12 sm:px-10 sm:py-16 lg:grid-cols-12 lg:items-center">
          <div className="space-y-6 lg:col-span-7">
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
              className="inline-flex items-center gap-2 rounded-full border border-glacier/40 bg-glacier/10 px-3 py-1 text-xs font-semibold text-glacier"
            >
              <CloudSun className="h-3.5 w-3.5" />
              Live weather · Estimated fares · Voice-first assistant
            </motion.div>

            <motion.h1
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.05 }}
              className="font-display text-4xl leading-[1.02] tracking-tight sm:text-6xl"
            >
              A delayed train should not ruin your{" "}
              <span className="text-gradient italic">entire journey.</span>
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.12 }}
              className="max-w-2xl text-sm text-mist sm:text-base"
            >
              Know whether you can still make your connection, when to switch, and what alternatives remain. Built for Indian winter rail and flight disruptions.
            </motion.p>

            <div className="flex flex-wrap gap-3">
              <Link href="/demo" className="btn btn-primary px-5 py-3">
                <Zap className="h-4 w-4" />
                Launch Winter Rescue Demo
                <ArrowRight className="h-4 w-4" />
              </Link>
              <button
                onClick={() => launchDemo("demo-in-winter-rail", "/command")}
                className="btn btn-outline border-white/20 bg-white/5 text-frostwhite hover:bg-white/10"
              >
                Open Command Centre
              </button>
              <Link href="/planner" className="btn btn-outline border-white/20 bg-white/5 text-frostwhite hover:bg-white/10">
                <Sparkles className="h-4 w-4 text-frost" />
                AI Trip Architect
              </Link>
              <Link href="/assistant" className="btn btn-outline border-glacier/30 bg-glacier/10 text-glacier hover:bg-glacier/20">
                <Compass className="h-4 w-4" />
                Ask YatraSaathi
              </Link>
            </div>
          </div>

          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45, delay: 0.1 }}
            className="card-surface rounded-3xl p-5 lg:col-span-5"
          >
            <div className="mb-4 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-muted">Compare journeys</span>
              <DataModeChip mode="ESTIMATED" />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <label className="text-xs font-semibold text-muted">
                From
                <input
                  value={origin}
                  onChange={(e) => setOrigin(e.target.value)}
                  className="field mt-1"
                  placeholder="Delhi"
                />
              </label>
              <label className="text-xs font-semibold text-muted">
                To
                <input
                  value={destination}
                  onChange={(e) => setDestination(e.target.value)}
                  className="field mt-1"
                  placeholder="Lucknow"
                />
              </label>
            </div>

            <div className="mt-2 grid grid-cols-3 gap-2">
              <label className="text-xs font-semibold text-muted">
                Date
                <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="field mt-1" />
              </label>
              <label className="text-xs font-semibold text-muted">
                Travellers
                <input
                  type="number"
                  min={1}
                  value={passengers}
                  onChange={(e) => setPassengers(Number(e.target.value))}
                  className="field mt-1"
                />
              </label>
              <label className="text-xs font-semibold text-muted">
                Budget (₹)
                <input
                  type="number"
                  min={0}
                  value={budget}
                  onChange={(e) => setBudget(e.target.value)}
                  placeholder="No limit"
                  className="field mt-1"
                />
              </label>
            </div>

            <div className="mt-3 grid grid-cols-4 gap-1.5 rounded-xl bg-[var(--bg)] p-1">
              {MODES.map((m) => (
                <button
                  key={m.id}
                  onClick={() => setMode(m.id)}
                  className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-bold transition ${
                    mode === m.id ? "bg-glacier text-navy shadow-glow" : "text-muted hover:text-[var(--text)]"
                  }`}
                >
                  <m.icon className="h-3.5 w-3.5" />
                  {m.label}
                </button>
              ))}
            </div>

            <button onClick={compare} disabled={comparing} className="btn btn-primary mt-4 w-full">
              {comparing ? "Comparing..." : "Compare options"}
              <ArrowRight className="h-4 w-4" />
            </button>

            {result && (
              <div className="mt-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div className="text-sm font-bold">
                    {plan?.origin?.name} → {plan?.destination?.name}
                  </div>
                  {weather?.status === "AVAILABLE" && (
                    <span className="chip">
                      <CloudSun className="h-3 w-3 text-glacier" />
                      {weather.condition}, {Math.round(weather.temperature_c)}°C
                    </span>
                  )}
                </div>
                {plan?.travel_date && (
                  <div className="text-[11px] font-semibold text-muted">
                    {plan.travel_date} · {plan.passengers || 1} traveller{plan.passengers > 1 ? "s" : ""} · totals shown per option
                  </div>
                )}
                <div className="space-y-2">
                  {(plan?.options || []).map((opt: any) => (
                    <div
                      key={opt.mode}
                      className={`flex items-center justify-between rounded-xl border p-3 transition ${
                        opt.mode === plan?.best_mode
                          ? "border-glacier/60 bg-glacier/10"
                          : "border-[var(--border)] bg-[var(--bg)]"
                      }`}
                    >
                      <div>
                        <div className="flex items-center gap-2 text-xs font-bold">
                          {opt.label}
                          {opt.mode === plan?.best_mode && (
                            <span className="rounded-full bg-glacier px-2 py-0.5 text-[9px] font-extrabold text-navy">
                              BEST
                            </span>
                          )}
                        </div>
                        <div className="text-[11px] text-muted">{opt.note}</div>
                      </div>
                      <div className="text-right">
                        <div className="font-mono text-sm font-bold text-glacier">{opt.fare_label}</div>
                        <div className="text-[10px] text-muted">{opt.duration_label}</div>
                        {opt.fare_total_estimate != null && (
                          <div className="text-[10px] font-semibold text-mist">
                            Total ≈ ₹{opt.fare_total_estimate.toLocaleString("en-IN")}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
                <p className="text-[10px] text-muted">{result.notice}</p>
              </div>
            )}
          </motion.div>
        </div>
      </section>
      <Reveal>
        <SectionHead
          eyebrow="Travel intelligence"
          title="Everything you need in one companion"
          description="Plan with weather, protect every connection, recover from delays, capture travel documents."
        />
      </Reveal>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { href: "/command", title: "Command Centre", desc: "Live journey status, alerts, and recovery options.", accent: "from-glacier/20 to-electric/10" },
          { href: "/intelligence", title: "Decision IQ", desc: "Risk scores, delay curves, and confidence.", accent: "from-electric/20 to-glacier/10" },
          { href: "/recovery", title: "Recovery", desc: "DecisionTwin what-if simulator.", accent: "from-sand/20 to-coralrisk/10" },
          { href: "/capture", title: "Smart Capture", desc: "OCR tickets and boarding passes.", accent: "from-glacier/20 to-sand/10" },
        ].map((c, i) => (
          <Reveal key={c.href} delay={i * 0.06}>
            <Link
              href={c.href}
              className={`card-surface block rounded-2xl bg-gradient-to-br ${c.accent} p-5 transition hover:-translate-y-1 hover:border-glacier/40`}
            >
              <div className="text-base font-bold">{c.title}</div>
              <p className="mt-1.5 text-xs text-muted">{c.desc}</p>
              <div className="mt-4 inline-flex items-center gap-1 text-xs font-bold text-glacier">
                Open <ArrowRight className="h-3.5 w-3.5" />
              </div>
            </Link>
          </Reveal>
        ))}
      </div>

      <section className="space-y-4">
        <Reveal>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <SectionHead
              eyebrow="Curated escapes"
              title="Featured global destinations"
              description="Cinematic starter catalog with live Open-Meteo weather. Fares and hours are estimates."
            />
            <Link href="/explore" className="btn btn-outline px-4 py-2 text-xs">
              Explore all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </Reveal>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {featured.map((d, i) => (
            <Reveal key={d.id} delay={i * 0.05}>
              <DestinationCard dest={d} />
            </Reveal>
          ))}
        </div>
      </section>

      <Reveal>
        <div className="card-surface flex flex-wrap items-center justify-between gap-4 rounded-3xl p-6">
          <div>
            <div className="eyebrow mb-1.5">Demo journey</div>
            <h3 className="font-display text-2xl tracking-tight">Winter rail connection under pressure</h3>
            <p className="mt-1.5 max-w-xl text-xs text-muted">
              A deterministic multimodal itinerary with a risky transfer. Inject delays, platform changes, and recovery options.
            </p>
          </div>
          <button
            onClick={() => launchDemo("demo-in-winter-rail", "/command")}
            className="btn btn-primary px-5 py-3"
          >
            <Zap className="h-4 w-4" />
            Launch demo
          </button>
        </div>
      </Reveal>
    </div>
  );
}
