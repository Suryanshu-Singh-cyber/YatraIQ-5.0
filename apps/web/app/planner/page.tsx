"use client";

import React, { useEffect, useState } from "react";
import { Calendar, CloudSnow, Sparkles, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { DataModeChip, SectionCard, StatusBadge } from "@/components/Badges";

export default function PlannerPage() {
  const { setToast } = useYatraStore();
  const [origin, setOrigin] = useState("Delhi");
  const [destination, setDestination] = useState("Jaipur");
  const [startDate, setStartDate] = useState("2026-01-25");
  const [days, setDays] = useState(3);
  const [budget, setBudget] = useState(22000);
  const [currency, setCurrency] = useState("INR");
  const [passengers, setPassengers] = useState(2);
  const [transport, setTransport] = useState("train");
  const [purpose, setPurpose] = useState("vacation");
  const [language, setLanguage] = useState("en");
  const [stepFree, setStepFree] = useState(false);
  const [generated, setGenerated] = useState<any>(null);
  const [savedList, setSavedList] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);

  const loadSaved = () => api.listItineraries().then((d) => setSavedList(d.itineraries || [])).catch(() => {});

  useEffect(() => {
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      if (sp.get("origin")) setOrigin(sp.get("origin")!);
      if (sp.get("destination")) setDestination(sp.get("destination")!);
      if (sp.get("mode")) setTransport(sp.get("mode")!);
      if (sp.get("date")) setStartDate(sp.get("date")!);
      if (sp.get("passengers")) setPassengers(Number(sp.get("passengers")));
    }
    loadSaved();
  }, []);

  const handleGenerate = async () => {
    setBusy(true);
    try {
      const res = await api.generateItinerary({
        origin,
        destination,
        start_date: startDate,
        days,
        budget,
        currency,
        passengers,
        preferred_transport: transport,
        travel_purpose: purpose,
        language,
        step_free_required: stepFree,
      });
      setGenerated(res.itinerary);
      loadSaved();
      setToast("Generated & saved weather-aware itinerary!", "success");
    } catch (e: any) {
      setToast(e.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await api.deleteItinerary(id);
      loadSaved();
      if (generated?.id === id) setGenerated(null);
      setToast("Itinerary removed.", "info");
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">AI Trip Architect</h1>
          <p className="text-xs text-slate-500 dark:text-mist/80">
            Weather-aware, budget-split multimodal itinerary builder. Suggestions are clearly marked as estimates.
          </p>
        </div>
        <DataModeChip mode="ESTIMATED" />
      </div>

      <SectionCard title="Design Your Journey">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="text-xs">
            Origin
            <input value={origin} onChange={(e) => setOrigin(e.target.value)} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs" />
          </label>
          <label className="text-xs">
            Destination
            <input value={destination} onChange={(e) => setDestination(e.target.value)} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs" />
          </label>
          <label className="text-xs">
            Start Date
            <input type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs" />
          </label>
          <label className="text-xs">
            Days
            <input type="number" min={1} max={14} value={days} onChange={(e) => setDays(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs" />
          </label>
          <label className="text-xs">
            Budget
            <input type="number" min={1000} value={budget} onChange={(e) => setBudget(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs" />
          </label>
          <label className="text-xs">
            Currency
            <select value={currency} onChange={(e) => setCurrency(e.target.value)} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs">
              <option value="INR">INR (₹)</option>
              <option value="USD">USD ($)</option>
              <option value="EUR">EUR (€)</option>
              <option value="CHF">CHF</option>
            </select>
          </label>
          <label className="text-xs">
            Preferred Transport
            <select value={transport} onChange={(e) => setTransport(e.target.value)} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs">
              <option value="train">Train</option>
              <option value="flight">Flight</option>
              <option value="bus">Bus / Coach</option>
              <option value="car">Car / Road Trip</option>
            </select>
          </label>
          <label className="text-xs">
            Travel Purpose
            <select value={purpose} onChange={(e) => setPurpose(e.target.value)} className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs">
              {["vacation", "business", "family", "examination", "interview", "religious_tourism", "adventure", "honeymoon", "medical_appointment", "flexible"].map((p) => (
                <option key={p} value={p}>{p.replaceAll("_", " ")}</option>
              ))}
            </select>
          </label>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={stepFree} onChange={(e) => setStepFree(e.target.checked)} />
              Step-free / Accessibility priority
            </label>
            <label className="flex items-center gap-2">
              Language:
              <select value={language} onChange={(e) => setLanguage(e.target.value)} className="rounded border border-[var(--border)] bg-[var(--bg)] px-2 py-1 text-xs">
                <option value="en">English</option>
                <option value="hi">Hindi</option>
                <option value="hinglish">Hinglish</option>
              </select>
            </label>
          </div>
          <button
            onClick={handleGenerate}
            disabled={busy}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-glacier to-electric px-5 py-2.5 text-xs font-bold text-navy hover:brightness-110 disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" />
            {busy ? "Generating…" : "Generate Weather-Aware Itinerary"}
          </button>
        </div>
      </SectionCard>

      {generated && (
        <div className="space-y-4">
          <SectionCard
            title={generated.title}
            subtitle={generated.disclaimer}
            right={<StatusBadge status={generated.travel_purpose} />}
          >
            <div className="mb-4 flex items-center gap-2 rounded-xl border border-frost/30 bg-electric/10 p-3 text-xs">
              <CloudSnow className="h-4 w-4 text-frost shrink-0" />
              <span>{generated.weather_note}</span>
            </div>

            <div className="mb-5 grid gap-2 sm:grid-cols-5">
              {Object.entries(generated.budget_breakdown)
                .filter(([k]) => !["currency", "note", "total"].includes(k))
                .map(([k, v]: any) => (
                  <div key={k} className="rounded-xl bg-[var(--bg)] p-3 text-center">
                    <div className="text-[10px] uppercase tracking-wider text-mist">{k}</div>
                    <div className="mt-1 font-mono text-sm font-bold text-glacier">
                      {v} {generated.currency}
                    </div>
                  </div>
                ))}
            </div>

            <div className="grid gap-4 md:grid-cols-3">
              {generated.days_plan.map((d: any) => (
                <div key={d.day} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-4">
                  <div className="mb-2 flex items-center gap-1.5 text-sm font-bold">
                    <Calendar className="h-4 w-4 text-glacier" /> Day {d.day}
                  </div>
                  <div className="space-y-2.5">
                    {d.activities.map((a: any, i: number) => (
                      <div key={i} className="border-t border-[var(--border)] pt-2 text-xs">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase text-electric dark:text-frost">
                          <span>{a.slot}</span>
                          <span>~{a.estimated_cost} {generated.currency}</span>
                        </div>
                        <div className="mt-0.5 font-semibold">{a.title}</div>
                        <div className="mt-0.5 text-[11px] text-slate-500 dark:text-mist/80">
                          Indoor backup: {a.indoor_alternative}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </SectionCard>
        </div>
      )}

      {savedList.length > 0 && (
        <SectionCard title="Saved Itineraries" subtitle="Persisted locally in SQLite">
          <div className="grid gap-3 md:grid-cols-2">
            {savedList.map((it) => (
              <div key={it.id} className="flex items-center justify-between rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3.5 text-xs">
                <button onClick={() => setGenerated(it)} className="text-left">
                  <div className="font-bold hover:text-glacier">{it.title}</div>
                  <div className="text-[11px] text-mist">{it.start_date} · {it.days} days · {it.budget_breakdown?.total} {it.currency}</div>
                </button>
                <button onClick={() => handleDelete(it.id)} className="rounded p-1.5 text-coralrisk hover:bg-coralrisk/10" aria-label="Delete itinerary">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </SectionCard>
      )}
    </div>
  );
}
