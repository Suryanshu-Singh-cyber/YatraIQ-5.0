"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  ArrowRight,
  Bus,
  Car,
  CloudSnow,
  Compass,
  Plane,
  ShieldCheck,
  Sparkles,
  TrainFront,
  TrendingDown,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import type { Destination } from "@/lib/types";
import { DataModeChip } from "@/components/Badges";

export default function LandingPage() {
  const router = useRouter();
  const { setActiveJourneyId, setToast } = useYatraStore();
  const [mode, setMode] = useState("train");
  const [origin, setOrigin] = useState("Lucknow");
  const [destination, setDestination] = useState("New Delhi");
  const [date, setDate] = useState("2026-01-15");
  const [passengers, setPassengers] = useState(1);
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

  return (
    <div className="space-y-12">
      {/* Cinematic Hero */}
      <section className="relative overflow-hidden rounded-3xl border border-[#203b5a] bg-navy px-6 py-12 text-frostwhite shadow-2xl sm:px-10 sm:py-16">
        <div className="pointer-events-none absolute inset-0 hero-mist" />
        <div className="pointer-events-none absolute -right-20 -top-20 h-72 w-72 rounded-full bg-glacier/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-electric/20 blur-3xl" />

        <div className="relative grid gap-10 lg:grid-cols-12 lg:items-center">
          <div className="space-y-6 lg:col-span-7">
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
              className="inline-flex items-center gap-2 rounded-full border border-glacier/40 bg-glacier/10 px-3 py-1 text-xs font-semibold text-glacier"
            >
              <CloudSnow className="h-3.5 w-3.5" />
              AWS Winter Hacks 2026 · Multimodal Recovery Intelligence
            </motion.div>

            <motion.h1
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.05 }}
              className="text-3xl font-extrabold leading-tight tracking-tight sm:text-5xl"
            >
              The world is yours to explore.{" "}
              <span className="bg-gradient-to-r from-glacier via-frost to-electric bg-clip-text text-transparent">
                Travel with intelligence.
              </span>
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, delay: 0.12 }}
              className="max-w-2xl text-sm text-mist sm:text-base"
            >
              Every journey. Every connection. One intelligent travel companion.
              YatraIQ answers the question standard booking apps ignore:{" "}
              <span className="font-semibold text-frostwhite">
                &ldquo;What should I do now, how certain is that recommendation, and what will I lose if I wait?&rdquo;
              </span>
            </motion.p>

            <div className="flex flex-wrap gap-3">
              <button
                onClick={() => launchDemo("demo-in-winter-rail", "/command")}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-glacier to-electric px-5 py-3 text-sm font-bold text-navy shadow-lg transition hover:brightness-110"
              >
                <Zap className="h-4 w-4" />
                Launch Winter Rail Demo
                <ArrowRight className="h-4 w-4" />
              </button>
              <Link
                href="/planner"
                className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/5 px-5 py-3 text-sm font-semibold text-frostwhite transition hover:bg-white/10"
              >
                <Sparkles className="h-4 w-4 text-frost" />
                AI Trip Architect
              </Link>
              <Link
                href="/assistant"
                className="inline-flex items-center gap-2 rounded-xl border border-glacier/30 bg-glacier/10 px-5 py-3 text-sm font-semibold text-glacier transition hover:bg-glacier/20"
              >
                Ask YatraSaathi (Hindi / EN)
              </Link>
            </div>
          </div>

          {/* Search & Mode Selector Card */}
          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.45, delay: 0.1 }}
            className="rounded-2xl border border-white/15 bg-ocean/85 p-5 backdrop-blur lg:col-span-5"
          >
            <div className="mb-4 flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-frost">
                Plan or Explore a Journey
              </span>
              <DataModeChip mode="ESTIMATED" />
            </div>

            <div className="mb-4 grid grid-cols-4 gap-1.5 rounded-xl bg-navy/70 p-1">
              {[
                { id: "train", label: "Train", icon: TrainFront },
                { id: "flight", label: "Flight", icon: Plane },
                { id: "bus", label: "Bus", icon: Bus },
                { id: "car", label: "Car", icon: Car },
              ].map((m) => {
                const Icon = m.icon;
                return (
                  <button
                    key={m.id}
                    onClick={() => setMode(m.id)}
                    className={`flex flex-col items-center gap-1 rounded-lg py-2 text-[11px] font-semibold transition ${
                      mode === m.id ? "bg-electric text-white" : "text-mist hover:bg-white/5"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {m.label}
                  </button>
                );
              })}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs text-mist">
                Origin
                <input
                  value={origin}
                  onChange={(e) => setOrigin(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-white/15 bg-navy/80 px-3 py-2 text-sm text-white outline-none focus:border-glacier"
                />
              </label>
              <label className="text-xs text-mist">
                Destination
                <input
                  value={destination}
                  onChange={(e) => setDestination(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-white/15 bg-navy/80 px-3 py-2 text-sm text-white outline-none focus:border-glacier"
                />
              </label>
              <label className="text-xs text-mist">
                Travel Date
                <input
                  type="date"
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-white/15 bg-navy/80 px-3 py-2 text-sm text-white outline-none focus:border-glacier"
                />
              </label>
              <label className="text-xs text-mist">
                Passengers
                <input
                  type="number"
                  min={1}
                  max={12}
                  value={passengers}
                  onChange={(e) => setPassengers(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-white/15 bg-navy/80 px-3 py-2 text-sm text-white outline-none focus:border-glacier"
                />
              </label>
            </div>

            <button
              onClick={() =>
                router.push(
                  `/planner?origin=${encodeURIComponent(origin)}&destination=${encodeURIComponent(destination)}&mode=${mode}&date=${date}&passengers=${passengers}`
                )
              }
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-glacier px-4 py-2.5 text-sm font-bold text-navy transition hover:brightness-110"
            >
              <Compass className="h-4 w-4" />
              Explore & Build AI Itinerary
            </button>
          </motion.div>
        </div>
      </section>

      {/* Core Innovation Strip */}
      <section className="grid gap-4 md:grid-cols-3">
        {[
          {
            icon: TrendingDown,
            title: "OptionDecay & Last Safe Switch",
            desc: "See the exact minute your cheaper backup expires — evaluated across +0 to +60 min using the real feasibility engine.",
            href: "/intelligence",
          },
          {
            icon: ShieldCheck,
            title: "SignalTrust & FogCast",
            desc: "Conflicting ETAs produce conservative arrival bounds instead of dangerous averages. Weather exposure stays separate from confirmed delays.",
            href: "/command",
          },
          {
            icon: CloudSnow,
            title: "DecisionTwin & RescueKit",
            desc: "Simulate +15m fog delays, gate changes, or sold-out seats without mutating your active journey. Ready fallback guidance when stranded.",
            href: "/recovery",
          },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.title}
              href={card.href}
              className="card-surface group rounded-2xl p-6 transition hover:-translate-y-0.5 hover:border-glacier/50"
            >
              <div className="mb-3 inline-flex rounded-xl bg-glacier/15 p-2.5 text-glacier">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="text-base font-bold group-hover:text-glacier transition">{card.title}</h3>
              <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-mist/85">{card.desc}</p>
            </Link>
          );
        })}
      </section>

      {/* 3 Deterministic Demo Journeys */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-bold tracking-tight">Interactive Disruption Demos</h2>
            <p className="text-xs text-slate-500 dark:text-mist/80">
              All three journeys share one canonical decision engine with explicit <span className="font-mono">SIMULATED</span> tagging.
            </p>
          </div>
          <DataModeChip mode="SIMULATED" />
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {[
            {
              id: "demo-in-winter-rail",
              tag: "Demo A · Primary",
              title: "Lucknow → Kanpur → New Delhi",
              subtitle: "Winter fog railway disruption, conflicting ETAs, platform change, OptionDecay, Hindi voice.",
              accent: "from-teal-500/20 to-blue-600/10",
            },
            {
              id: "demo-intl-flight",
              tag: "Demo B · International",
              title: "London LHR → Frankfurt → Zurich",
              subtitle: "Snow de-icing delay, GMT→CET timezone rollover, Schengen transfer bounds & ICE rail backup.",
              accent: "from-blue-500/20 to-indigo-600/10",
            },
            {
              id: "demo-multimodal-swiss",
              tag: "Demo C · Multimodal Tourism",
              title: "Zurich → Lucerne → Interlaken",
              subtitle: "Train + Coach + Lakeside Taxi with weather-aware viewpoint deadline impact.",
              accent: "from-cyan-500/20 to-emerald-600/10",
            },
          ].map((d) => (
            <button
              key={d.id}
              onClick={() => launchDemo(d.id, "/command")}
              className={`card-surface rounded-2xl bg-gradient-to-br ${d.accent} p-5 text-left transition hover:-translate-y-0.5 hover:border-electric/60`}
            >
              <span className="text-[11px] font-bold uppercase tracking-wider text-glacier">{d.tag}</span>
              <h3 className="mt-1.5 text-base font-bold">{d.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-mist/85">{d.subtitle}</p>
              <div className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-electric dark:text-frost">
                Open Command Centre <ArrowRight className="h-3.5 w-3.5" />
              </div>
            </button>
          ))}
        </div>
      </section>

      {/* Featured Global Destinations */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold tracking-tight">Featured Global Destinations</h2>
            <p className="text-xs text-slate-500 dark:text-mist/80">
              Curated starter catalog with real Open-Meteo coordinates. No fabricated live opening hours or fares.
            </p>
          </div>
          <Link href="/explore" className="text-xs font-semibold text-glacier hover:underline">
            Explore all destinations →
          </Link>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {featured.map((d) => (
            <Link
              key={d.id}
              href={`/explore?dest=${d.id}`}
              className="group overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)] transition hover:-translate-y-0.5 hover:shadow-lg"
            >
              <div className={`h-28 bg-gradient-to-br ${d.image_gradient} p-4 flex flex-col justify-between text-white`}>
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-black/35 px-2.5 py-0.5 text-[10px] font-semibold backdrop-blur">
                    {d.country}
                  </span>
                  <span className="rounded-full bg-black/35 px-2.5 py-0.5 text-[10px] font-semibold backdrop-blur">
                    {d.budget_tier}
                  </span>
                </div>
                <div className="text-lg font-bold leading-tight">{d.name}</div>
              </div>
              <div className="p-4">
                <p className="line-clamp-2 text-xs text-slate-600 dark:text-mist/85">{d.description}</p>
                <div className="mt-3 flex items-center justify-between text-[11px] text-slate-500 dark:text-mist/70">
                  <span>Best: {d.best_season}</span>
                  <span className="font-mono font-semibold text-glacier">~₹{d.estimated_daily_cost.INR}/day*</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
