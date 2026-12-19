"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Clock,
  CloudFog,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import { api, formatLocalTime } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { DataModeChip, SectionCard, StatusBadge } from "@/components/Badges";
import { PageIntro, Reveal } from "@/components/ui/Premium";
import { RouteVisualizer } from "@/components/RouteVisualizer";
import { RippleGraph } from "@/components/RippleGraph";

export default function CommandCentrePage() {
  const { journey, assessment, alerts, loading, refreshActive, setToast } = useYatraStore();
  const [injecting, setInjecting] = useState(false);

  useEffect(() => {
    if (!journey) refreshActive();
  }, [journey, refreshActive]);

  const handleInjectConflict = async () => {
    if (!journey) return;
    if (typeof navigator !== "undefined" && !navigator.onLine) {
      setToast("You are offline. Connect to inject a demo conflict.", "warn");
      return;
    }
    setInjecting(true);
    try {
      await api.injectConflictDemo(journey.id);
      await refreshActive();
      setToast("Injected conflicting +34m delay & platform/gate change. Recalculated!", "warn");
    } catch (e: any) {
      setToast(e.message, "error");
    } finally {
      setInjecting(false);
    }
  };

  if (loading && !assessment) {
    return (
      <div className="space-y-4">
        <div className="h-32 animate-pulse rounded-2xl bg-[var(--surface)]" />
        <div className="h-44 animate-pulse rounded-2xl bg-[var(--surface)]" />
      </div>
    );
  }

  if (!journey || !assessment) {
    return (
      <SectionCard title="Journey Command Centre">
        <p className="text-sm text-mist">No active journey loaded. Make sure the FastAPI backend is running on port 5050.</p>
        <button onClick={refreshActive} className="mt-3 rounded-lg bg-glacier px-4 py-2 text-xs font-bold text-navy">
          Retry Connection
        </button>
      </SectionCard>
    );
  }

  const ww = assessment.waitwise;
  const conn = assessment.connection;
  const best = assessment.recovery.best_candidate;

  return (
    <div className="space-y-6">
      <Reveal>
        <PageIntro
          eyebrow="Journey command centre"
          title="Journey Command Centre"
          description={journey.name}
          right={
            <div className="flex flex-wrap items-center gap-2">
              <DataModeChip mode={assessment.data_mode} />
              <span className="rounded-md border border-[var(--border)] px-2 py-0.5 text-[11px] font-mono">Rev {assessment.revision}</span>
            </div>
          }
        />
      </Reveal>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleInjectConflict}
            disabled={injecting}
            className="inline-flex items-center gap-1.5 rounded-xl border border-amberwarn/40 bg-amberwarn/15 px-3.5 py-2 text-xs font-bold text-amber-800 dark:text-amberwarn transition hover:bg-amberwarn/25 disabled:opacity-60"
          >
            <Zap className="h-3.5 w-3.5" />
            {injecting ? "Injecting…" : "Demo Step: Inject Conflict"}
          </button>
          <button
            onClick={refreshActive}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] px-3.5 py-2 text-xs font-semibold hover:bg-white/5"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>

      {/* Above-the-fold 5-second answer hero */}
      <div
        className={`rounded-2xl border p-5 shadow-md ${
          ww.urgency === "CRITICAL"
            ? "border-coralrisk/50 bg-coralrisk/10"
            : ww.urgency === "HIGH"
              ? "border-amberwarn/50 bg-amberwarn/10"
              : "border-glacier/45 bg-glacier/10"
        }`}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600 dark:text-frost">
                What should I do now?
              </span>
              <StatusBadge status={ww.urgency} />
              <StatusBadge status={conn.status} />
            </div>
            <h2 className="text-xl font-extrabold leading-snug sm:text-2xl">{ww.headline}</h2>
            <p className="text-xs text-slate-600 dark:text-mist">
              {ww.reasons.join(" · ")}
            </p>
          </div>
          <div className="flex flex-col gap-2 sm:items-end">
            <Link
              href="/intelligence"
              className="inline-flex items-center gap-1.5 rounded-xl bg-navy px-4 py-2.5 text-xs font-bold text-frostwhite dark:bg-glacier dark:text-navy"
            >
              Open OptionDecay <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link href="/recovery" className="text-xs font-semibold text-electric dark:text-frost hover:underline">
              Compare Recovery Options →
            </Link>
          </div>
        </div>
      </div>

      {/* Key KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <SectionCard>
          <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-mist">
            <Clock className="h-4 w-4 text-glacier" />
            Connection Slack Bounds
          </div>
          <div className="mt-2 text-2xl font-extrabold font-mono">
            {conn.worst_slack_minutes > 500 ? "N/A" : `${conn.worst_slack_minutes}m to +${conn.best_slack_minutes}m`}
          </div>
          <p className="mt-1 text-[11px] text-slate-500 dark:text-mist/75">
            Transfer: {conn.transfer_bounds.min_transfer_minutes}–{conn.transfer_bounds.max_transfer_minutes}m + {conn.transfer_bounds.safety_buffer_minutes}m buffer
          </p>
        </SectionCard>

        <SectionCard>
          <div className="flex items-center justify-between text-xs font-medium text-slate-500 dark:text-mist">
            <span className="flex items-center gap-1.5">
              <CloudFog className="h-4 w-4 text-frost" /> Weather Exposure
            </span>
            <DataModeChip mode={assessment.weather.data_mode} />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-extrabold">{assessment.weather.exposure_level}</span>
            <span className="text-xs font-mono text-mist">({assessment.weather.exposure_score}/100)</span>
          </div>
          <p className="mt-1 truncate text-[11px] text-slate-500 dark:text-mist/75">
            {assessment.weather.condition || "Separate from confirmed delays"}
            {assessment.weather.temperature_c != null ? ` · ${assessment.weather.temperature_c}°C` : ""}
          </p>
        </SectionCard>

        <SectionCard>
          <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-mist">
            <ShieldAlert className="h-4 w-4 text-amberwarn" />
            Decision Window (LSS)
          </div>
          <div className="mt-2 text-2xl font-extrabold font-mono">
            {best ? `${best.minutes_to_last_safe_switch} min` : "None"}
          </div>
          <p className="mt-1 truncate text-[11px] text-slate-500 dark:text-mist/75">
            {best ? `Best backup: ${best.title}` : "Seek passenger assistance"}
          </p>
        </SectionCard>

        <SectionCard>
          <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-mist">
            <Sparkles className="h-4 w-4 text-electric" />
            SignalTrust Evidence
          </div>
          <div className="mt-2 text-2xl font-extrabold font-mono">
            {assessment.signal_trust.fresh_source_count} Fresh
          </div>
          <p className="mt-1 text-[11px] text-slate-500 dark:text-mist/75">
            {assessment.signal_trust.conflict_detected
              ? `Conflict spread: ${assessment.signal_trust.conflict_spread_minutes}m`
              : `${assessment.signal_trust.duplicate_count} dup filtered · ${assessment.signal_trust.stale_source_count} stale`}
          </p>
        </SectionCard>
      </div>

      {/* Animated Multimodal Route */}
      <RouteVisualizer legs={journey.legs} connectionStatus={conn.status} />

      {/* Change Watch — material changes since the previous evaluation */}
      {assessment.change_watch && (
        <SectionCard
          title="Change Watch"
          subtitle={assessment.change_watch.note}
          right={<StatusBadge status={assessment.change_watch.has_material_change ? "MATERIAL_CHANGE" : "NO_MATERIAL_CHANGE"} />}
        >
          {assessment.change_watch.changes.length === 0 ? (
            <p className="text-xs text-mist">No material change detected since the previous evaluation.</p>
          ) : (
            <div className="grid gap-2.5 md:grid-cols-2">
              {assessment.change_watch.changes.map((c, i) => (
                <div key={`${c.kind}-${i}`} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{c.what_changed}</span>
                    <StatusBadge status={c.severity} />
                  </div>
                  <p className="mt-1 text-[11px] text-mist">{c.why_it_matters}</p>
                  <p className="mt-1 text-[10px] text-mist/80">Verify: {c.verify}</p>
                  <p className="mt-1 font-mono text-[10px] text-amberwarn">
                    Estimated decision time remaining: {c.decision_window_minutes != null ? `${c.decision_window_minutes} min` : "n/a"}
                  </p>
                </div>
              ))}
            </div>
          )}
        </SectionCard>
      )}

      {/* Lower grid: Material Alerts, Downstream Ripple, Smart Data Requests */}
      <div className="grid gap-4 lg:grid-cols-3">
        <SectionCard title="Material Alerts" subtitle="Deduplicated AlertBrain stream">
          {alerts.length === 0 ? (
            <p className="text-xs text-slate-500 dark:text-mist/75">No material alerts triggered yet.</p>
          ) : (
            <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
              {alerts.slice(0, 6).map((a: any) => (
                <div key={a.id || a.dedup_key} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 text-xs font-bold">
                      <AlertTriangle className="h-3.5 w-3.5 text-amberwarn" />
                      {a.title}
                    </span>
                    <StatusBadge status={a.severity} />
                  </div>
                  <p className="mt-1 text-[11px] text-slate-600 dark:text-mist/85">{a.message}</p>
                  {a.what_changed && (
                    <p className="mt-1 text-[10px] text-slate-500 dark:text-mist/75">Changed: {a.what_changed}</p>
                  )}
                  {a.why_it_matters && (
                    <p className="mt-0.5 text-[10px] text-slate-500 dark:text-mist/75">Why it matters: {a.why_it_matters}</p>
                  )}
                  {a.verify && (
                    <p className="mt-0.5 text-[10px] text-slate-500 dark:text-mist/75">Verify: {a.verify}</p>
                  )}
                  {a.decision_window_minutes != null && (
                    <p className="mt-0.5 text-[10px] font-mono text-amberwarn">Estimated decision window: {a.decision_window_minutes} min</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard title="Downstream Impact (JourneyGraph)" subtitle="Real nodes and edges from the canonical engine">
          <RippleGraph ripple={assessment.ripple} />
          <p className="mb-2 mt-3 text-[11px] text-mist">
            Original arrival: {formatLocalTime(assessment.ripple.recovery_comparison.original_final_arrival)}
            {assessment.ripple.recovery_comparison.proposed_title
              ? ` · With ${assessment.ripple.recovery_comparison.proposed_title}: ${formatLocalTime(assessment.ripple.recovery_comparison.proposed_recovery_arrival)}`
              : " · No recovery option selected"}
          </p>
          <div className="space-y-2.5">
            {assessment.ripple.commitments.map((c) => (
              <div key={c.id} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold">{c.title}</span>
                  <StatusBadge status={c.impact} />
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px] text-slate-500 dark:text-mist/80">
                  <span>{formatLocalTime(c.deadline)} {c.hard_deadline ? "(Hard)" : "(Soft)"}</span>
                  <span className="font-mono">Margin: {c.margin_minutes}m</span>
                </div>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Smart Data Requests" subtitle="Minimum missing facts that could flip the recommendation">
          <div className="space-y-2.5">
            {assessment.smart_data_requests.length === 0 ? (
              <p className="text-xs text-mist/80">All key decision inputs are currently covered.</p>
            ) : (
              assessment.smart_data_requests.map((s) => (
                <Link
                  key={s.id}
                  href={s.action_route}
                  className="block rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 transition hover:border-glacier/60"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold">{s.question}</span>
                    <StatusBadge status={s.priority} />
                  </div>
                  <p className="mt-1 text-[11px] text-slate-500 dark:text-mist/80">{s.why}</p>
                </Link>
              ))
            )}
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
