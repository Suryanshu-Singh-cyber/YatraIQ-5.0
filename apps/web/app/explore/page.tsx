"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Bookmark, MapPin, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import type { Destination } from "@/lib/types";
import { DataModeChip, SectionCard } from "@/components/Badges";

const CATEGORIES = ["all", "mountains", "winter", "beaches", "heritage", "culture", "adventure", "nature", "food", "shopping", "family", "budget"];

export default function ExplorePage() {
  const { setToast } = useYatraStore();
  const [destinations, setDestinations] = useState<Destination[]>([]);
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<any>(null);
  const [savedIds, setSavedIds] = useState<Set<string>>(new Set());

  const loadList = async (cat: string, q: string) => {
    try {
      const res = await api.destinations(cat, q);
      setDestinations(res.destinations || []);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadList(category, query);
    api.savedDestinations().then((d) => setSavedIds(new Set((d.destinations || []).map((x: any) => x.id)))).catch(() => {});
  }, [category]);

  const openDetail = async (id: string) => {
    try {
      const d = await api.destinationDetail(id);
      setSelected(d);
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  const toggleSave = async (id: string) => {
    try {
      if (savedIds.has(id)) {
        await api.removeSavedDestination(id);
        const next = new Set(savedIds);
        next.delete(id);
        setSavedIds(next);
        setToast("Removed from saved destinations.", "info");
      } else {
        await api.saveDestination(id);
        const next = new Set(savedIds);
        next.add(id);
        setSavedIds(next);
        setToast("Saved destination to My Trips!", "success");
      }
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Global Tourism Explorer</h1>
          <p className="text-xs text-slate-500 dark:text-mist/80">
            Curated starter catalog across 10 countries. Live weather powered by Open-Meteo; prices are estimates only.
          </p>
        </div>
        <DataModeChip mode="ESTIMATED" />
      </div>

      {/* Search & Filters */}
      <div className="space-y-3">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-mist" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadList(category, query)}
              placeholder="Search destinations, countries, or vibes (e.g. Switzerland, winter, Japan)…"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] py-2 pl-9 pr-3 text-xs outline-none focus:border-glacier"
            />
          </div>
          <button
            onClick={() => loadList(category, query)}
            className="rounded-xl bg-electric px-4 py-2 text-xs font-bold text-white"
          >
            Search
          </button>
        </div>

        <div className="flex gap-1.5 overflow-x-auto pb-1">
          {CATEGORIES.map((c) => (
            <button
              key={c}
              onClick={() => setCategory(c)}
              className={`whitespace-nowrap rounded-full px-3.5 py-1 text-[11px] font-semibold capitalize transition ${
                category === c ? "bg-glacier text-navy" : "border border-[var(--border)] bg-[var(--surface)] hover:bg-white/5"
              }`}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

      {/* Detail panel if selected */}
      {selected && (
        <SectionCard
          title={`${selected.destination.name}, ${selected.destination.country}`}
          subtitle={`Coordinates: ${selected.destination.lat}, ${selected.destination.lon} · Best season: ${selected.destination.best_season}`}
          right={
            <button onClick={() => setSelected(null)} className="text-xs font-semibold text-mist hover:text-white">
              Close ✕
            </button>
          }
        >
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2 space-y-3">
              <p className="text-sm text-slate-600 dark:text-mist">{selected.destination.description}</p>
              <div className="grid gap-2 sm:grid-cols-2">
                {selected.destination.attractions.map((a: any, i: number) => (
                  <div key={i} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                    <div className="font-bold">{a.title}</div>
                    <div className="mt-1 text-[11px] text-mist">
                      {a.category} · ~{a.duration}h · Indoor alt: {a.indoor_alt}
                    </div>
                  </div>
                ))}
              </div>
              <Link
                href={`/planner?destination=${encodeURIComponent(selected.destination.city)}`}
                className="inline-flex rounded-xl bg-glacier px-4 py-2 text-xs font-bold text-navy"
              >
                Build Itinerary for {selected.destination.city} →
              </Link>
            </div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-4 text-xs space-y-2">
              <div className="flex items-center justify-between font-bold">
                <span>Live Weather (Open-Meteo)</span>
                <DataModeChip mode={selected.weather.data_mode} />
              </div>
              <div className="text-2xl font-extrabold font-mono">
                {selected.weather.temperature_c != null ? `${selected.weather.temperature_c}°C` : "Offline"}
              </div>
              <div>{selected.weather.condition}</div>
              <div className="text-[11px] text-mist">Exposure: {selected.weather.exposure_level} ({selected.weather.exposure_score}/100)</div>
            </div>
          </div>
        </SectionCard>
      )}

      {/* Cards Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {destinations.map((d) => {
          const isSaved = savedIds.has(d.id);
          return (
            <div key={d.id} className="card-surface overflow-hidden rounded-2xl transition hover:-translate-y-0.5 hover:shadow-lg">
              <div className={`h-32 bg-gradient-to-br ${d.image_gradient} p-4 flex flex-col justify-between text-white`}>
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1 rounded-full bg-black/35 px-2.5 py-0.5 text-[10px] font-semibold">
                    <MapPin className="h-3 w-3" /> {d.country}
                  </span>
                  <button
                    onClick={() => toggleSave(d.id)}
                    aria-label="Save destination"
                    className={`rounded-full p-1.5 backdrop-blur ${isSaved ? "bg-glacier text-navy" : "bg-black/35 text-white hover:bg-black/60"}`}
                  >
                    <Bookmark className="h-3.5 w-3.5" fill={isSaved ? "currentColor" : "none"} />
                  </button>
                </div>
                <div className="text-lg font-extrabold">{d.name}</div>
              </div>
              <div className="p-4 space-y-3">
                <p className="line-clamp-2 text-xs text-slate-600 dark:text-mist/85">{d.description}</p>
                <div className="flex flex-wrap gap-1">
                  {d.categories.slice(0, 4).map((cat) => (
                    <span key={cat} className="rounded-md bg-[var(--bg)] px-2 py-0.5 text-[10px] capitalize text-mist">
                      {cat}
                    </span>
                  ))}
                </div>
                <div className="flex items-center justify-between pt-1">
                  <span className="font-mono text-xs font-semibold text-glacier">~₹{d.estimated_daily_cost.INR}/day*</span>
                  <button
                    onClick={() => openDetail(d.id)}
                    className="rounded-lg border border-glacier/40 px-3 py-1 text-xs font-semibold text-glacier hover:bg-glacier/15"
                  >
                    Details & Weather
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
