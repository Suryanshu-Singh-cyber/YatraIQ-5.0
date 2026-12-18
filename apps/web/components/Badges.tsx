"use client";

import React from "react";

export function StatusBadge({ status }: { status?: string | null }) {
  const s = (status || "UNKNOWN").toUpperCase();
  let cls = "bg-slate-500/15 text-slate-600 dark:text-mist border-slate-500/30";
  if (s.includes("FEASIBLE_UNDER") || s === "ON_TIME" || s === "PASS" || s === "LOW" || s === "STRONG" || s === "ok") {
    cls = "bg-glacier/15 text-teal-700 dark:text-glacier border-glacier/40";
  } else if (s.includes("UNCERTAIN") || s.includes("WARNING") || s.includes("MODERATE") || s.includes("MEDIUM") || s.includes("AT_RISK") || s.includes("VERIFY")) {
    cls = "bg-amberwarn/15 text-amber-700 dark:text-amberwarn border-amberwarn/40";
  } else if (s.includes("INFEASIBLE") || s.includes("CRITICAL") || s.includes("BREACHED") || s.includes("REJECTED") || s === "HIGH" || s.includes("SWITCH") || s.includes("ASSISTANCE")) {
    cls = "bg-coralrisk/15 text-red-700 dark:text-coralrisk border-coralrisk/40";
  }
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide ${cls}`}>
      {s.replaceAll("_", " ")}
    </span>
  );
}

export function DataModeChip({ mode }: { mode?: string | null }) {
  const m = (mode || "SIMULATED").toUpperCase();
  const color =
    m === "LIVE"
      ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/35"
      : m === "CACHED"
        ? "bg-electric/15 text-blue-700 dark:text-frost border-electric/35"
        : m === "PASSENGER_OBSERVED" || m === "USER_ENTERED"
          ? "bg-glacier/15 text-teal-700 dark:text-glacier border-glacier/35"
          : "bg-slate-500/15 text-slate-600 dark:text-mist border-slate-500/30";
  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[10px] font-mono font-semibold uppercase ${color}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${m === "LIVE" ? "bg-emerald-400" : "bg-current"}`} />
      {m}
    </span>
  );
}

export function SectionCard({
  title,
  subtitle,
  right,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  right?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`card-surface rounded-2xl p-5 shadow-sm transition-shadow hover:shadow-md ${className}`}>
      {(title || right) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div>
            {title && <h3 className="text-base font-semibold tracking-tight">{title}</h3>}
            {subtitle && <p className="mt-0.5 text-xs text-slate-500 dark:text-mist/80">{subtitle}</p>}
          </div>
          {right}
        </div>
      )}
      {children}
    </div>
  );
}
