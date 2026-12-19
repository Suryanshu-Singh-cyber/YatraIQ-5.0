"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Bookmark, MapPin, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import type { Destination } from "@/lib/types";
import { DataModeChip, SectionCard } from "@/components/Badges";
import { DestinationCard } from "@/components/DestinationCard";
import { PageIntro, Reveal } from "@/components/ui/Premium";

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
      <Reveal>
        <PageIntro
          eyebrow="Global explorer"
          title="Find your next destination"
          description="Curated starter catalog across 10 countries. Live weather by Open-Meteo. Prices are estimates only."
          right={<DataModeChip mode="ESTIMATED" />}
        />
      </Reveal>

      <Reveal>
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-mist" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadList(category, query)}
              placeholder="Search destinations, countries, or vibes (e.g. Switzerland, winter, Japan)…"
              className="field pl-9"
            />
          </div>
          <button
            onClick={() => loadList(category, query)}
            className="btn btn-primary px-5"
          >
            Search
          </button>
        </div>
      </Reveal>

      <Reveal>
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
      </Reveal>

      {selected && (
        <Reveal>
          <SectionCard
            title={`${selected.destination.name}, ${selected.destination.country}`}
            subtitle={`Coordinates: ${selected.destination.lat}, ${selected.destination.lon} · Best season: ${selected.destination.best_season}`}
            right={
              <button onClick={() => setSelected(null)} className="text-xs font-semibold text-mist hover:text-[var(--text)]">
                Close ✕
              </button>
            }
          >
            <div className="grid gap-4 lg:grid-cols-3">
              <div className="lg:col-span-2 space-y-3">
                <p className="text-sm text-muted">{selected.destination.description}</p>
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
                  className="btn btn-primary px-4 py-2 text-xs"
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
        </Reveal>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {destinations.map((d, i) => (
          <Reveal key={d.id} delay={i * 0.03}>
            <DestinationCard
              dest={d}
              saved={savedIds.has(d.id)}
              onSave={toggleSave}
              onOpen={openDetail}
            />
          </Reveal>
        ))}
      </div>
    </div>
  );
}
