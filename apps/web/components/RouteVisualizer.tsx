"use client";

import React from "react";
import { Bus, Car, Footprints, Plane, TrainFront } from "lucide-react";
import type { JourneyLeg } from "@/lib/types";
import { formatLocalTime } from "@/lib/api";

function ModeIcon({ mode, className = "h-4 w-4" }: { mode: string; className?: string }) {
  if (mode === "flight") return <Plane className={className} />;
  if (mode === "bus") return <Bus className={className} />;
  if (mode === "car" || mode === "taxi") return <Car className={className} />;
  if (mode === "walk") return <Footprints className={className} />;
  return <TrainFront className={className} />;
}

export function RouteVisualizer({
  legs,
  connectionStatus,
}: {
  legs: JourneyLeg[];
  connectionStatus?: string;
}) {
  const statusColor =
    connectionStatus === "INFEASIBLE"
      ? "#F07870"
      : connectionStatus === "UNCERTAIN"
        ? "#F2B84B"
        : "#56C7C5";

  return (
    <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-navy p-5 text-frostwhite dark:border-[#203b5a]">
      <div className="pointer-events-none absolute inset-0 hero-mist opacity-70" />
      <div className="relative">
        <div className="mb-3 flex items-center justify-between text-xs text-frost/80">
          <span className="font-medium uppercase tracking-wider">Live Multimodal Corridor</span>
          <span className="font-mono">{legs.length} Leg{legs.length > 1 ? "s" : ""}</span>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          {legs.map((leg, idx) => (
            <div key={leg.id} className="relative flex flex-col gap-2 rounded-xl border border-white/10 bg-ocean/80 p-3.5">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-electric/20 px-2 py-0.5 text-[11px] font-semibold text-frost">
                  <ModeIcon mode={leg.mode} className="h-3.5 w-3.5" />
                  {leg.mode.toUpperCase()} {leg.service_id}
                </span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                    leg.source_status === "DELAYED"
                      ? "bg-coralrisk/25 text-coralrisk"
                      : "bg-glacier/20 text-glacier"
                  }`}
                >
                  {leg.source_status}
                </span>
              </div>

              <div className="flex items-center justify-between gap-2 pt-1">
                <div>
                  <div className="text-lg font-bold leading-none">{leg.origin.code}</div>
                  <div className="mt-1 text-[11px] text-mist/80">{formatLocalTime(leg.scheduled_departure)}</div>
                </div>

                <svg viewBox="0 0 100 20" className="h-5 w-24 shrink-0">
                  <line x1="6" y1="10" x2="94" y2="10" stroke="#2d4c6e" strokeWidth="2.5" strokeLinecap="round" />
                  <line
                    x1="6"
                    y1="10"
                    x2="94"
                    y2="10"
                    stroke={idx === 0 ? statusColor : "#4F8CFF"}
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    className="animate-route-dash"
                  />
                  <circle cx="8" cy="10" r="3.5" fill="#56C7C5" />
                  <circle cx="92" cy="10" r="3.5" fill="#4F8CFF" />
                </svg>

                <div className="text-right">
                  <div className="text-lg font-bold leading-none">{leg.destination.code}</div>
                  <div className="mt-1 text-[11px] text-mist/80">{formatLocalTime(leg.scheduled_arrival)}</div>
                </div>
              </div>

              <div className="flex items-center justify-between border-t border-white/10 pt-2 text-[11px] text-mist/80">
                <span>{leg.origin.city} → {leg.destination.city}</span>
                <span className="font-mono text-frost">{leg.platform_or_gate_dest || "TBD"}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
