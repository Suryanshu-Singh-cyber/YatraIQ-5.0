"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, LifeBuoy, SlidersHorizontal, XCircle } from "lucide-react";
import { api, formatLocalTime } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import type { Assessment } from "@/lib/types";
import { DataModeChip, SectionCard, StatusBadge } from "@/components/Badges";
import { PageIntro, Reveal } from "@/components/ui/Premium";

export default function RecoveryPage() {
  const { journey, assessment, refreshActive, setToast } = useYatraStore();
  const [filter, setFilter] = useState<"balanced" | "fastest" | "cheapest" | "fewest_transfers">("balanced");

  // DecisionTwin controls
  const [delay, setDelay] = useState(0);
  const [waitMin, setWaitMin] = useState(0);
  const [extraTransfer, setExtraTransfer] = useState(0);
  const [platChanged, setPlatChanged] = useState(false);
  const [soldOutCheapest, setSoldOutCheapest] = useState(false);
  const [simResult, setSimResult] = useState<Assessment | null>(null);
  const [simulating, setSimulating] = useState(false);

  useEffect(() => {
    if (!assessment) refreshActive();
  }, [assessment, refreshActive]);

  const runSimulation = async () => {
    if (!journey) return;
    setSimulating(true);
    try {
      const res = await api.simulate(journey.id, {
        first_leg_delay_minutes: delay,
        wait_minutes: waitMin,
        extra_transfer_minutes: extraTransfer,
        platform_or_gate_changed: platChanged,
        mark_cheapest_sold_out: soldOutCheapest,
      });
      setSimResult(res.simulation);
      setToast("DecisionTwin simulation completed (active journey untouched).", "info");
    } catch (e: any) {
      setToast(e.message, "error");
    } finally {
      setSimulating(false);
    }
  };

  const approveCandidate = async (candidateId: string, requiresAck: boolean) => {
    if (!journey) return;
    if (typeof navigator !== "undefined" && !navigator.onLine) {
      setToast("You are offline. Plan approval needs live verification — reconnect first.", "warn");
      return;
    }
    try {
      await api.approveRecovery(journey.id, {
        candidate_id: candidateId,
        expected_revision: journey.revision,
        acknowledge_unverified_booking: requiresAck,
        notes: "Approved from YatraIQ Recovery interface (conditional plan only).",
      });
      await refreshActive();
      setToast("Conditional recovery proposal saved (no real booking performed).", "success");
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  if (!journey || !assessment) {
    return <div className="h-64 animate-pulse rounded-2xl bg-[var(--surface)]" />;
  }

  const activeData = simResult || assessment;
  const pickId = activeData.recovery.picks[filter];
  const ordered = [...activeData.recovery.feasible].sort((a, b) => {
    if (a.id === pickId) return -1;
    if (b.id === pickId) return 1;
    if (filter === "fastest") return a.arrival.localeCompare(b.arrival);
    if (filter === "cheapest") return a.estimated_cost - b.estimated_cost;
    if (filter === "fewest_transfers") return a.transfers - b.transfers;
    return b.score - a.score;
  });

  return (
    <div className="space-y-6">
      <Reveal>
        <PageIntro
          eyebrow="Recovery"
          title="Recovery & DecisionTwin"
          description="Ranked conditional recovery plans with isolated what-if simulation. Active state is never mutated by simulations."
          right={simResult ? (
            <button
              onClick={() => setSimResult(null)}
              className="rounded-lg border border-amberwarn/50 bg-amberwarn/15 px-3 py-1.5 text-xs font-bold text-amberwarn"
            >
              Exit Simulation View (Showing Sandbox)
            </button>
          ) : undefined}
        />
      </Reveal>

      {/* DecisionTwin Controls */}
      <SectionCard
        title="DecisionTwin What-If Simulator"
        subtitle="Test extra fog delay, waiting time, platform changes, or sold-out alternatives"
        right={<SlidersHorizontal className="h-4 w-4 text-glacier" />}
      >
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <label className="text-xs">
            First-leg delay: <span className="font-mono font-bold text-glacier">{delay >= 0 ? `+${delay}` : delay}m</span>
            <input type="range" min={-15} max={90} step={5} value={delay} onChange={(e) => setDelay(Number(e.target.value))} className="mt-2 w-full accent-[#56C7C5]" />
          </label>
          <label className="text-xs">
            Wait before switching: <span className="font-mono font-bold text-amberwarn">+{waitMin}m</span>
            <input type="range" min={0} max={60} step={5} value={waitMin} onChange={(e) => setWaitMin(Number(e.target.value))} className="mt-2 w-full accent-[#F2B84B]" />
          </label>
          <label className="text-xs">
            Extra transfer time: <span className="font-mono font-bold text-frost">+{extraTransfer}m</span>
            <input type="range" min={0} max={45} step={5} value={extraTransfer} onChange={(e) => setExtraTransfer(Number(e.target.value))} className="mt-2 w-full accent-[#4F8CFF]" />
          </label>
          <div className="flex flex-col justify-center gap-2 text-xs">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={platChanged} onChange={(e) => setPlatChanged(e.target.checked)} />
              Platform/gate changed
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={soldOutCheapest} onChange={(e) => setSoldOutCheapest(e.target.checked)} />
              Cheapest option sold out
            </label>
          </div>
          <div className="flex items-center">
            <button
              onClick={runSimulation}
              disabled={simulating}
              className="w-full rounded-xl bg-gradient-to-r from-glacier to-electric px-4 py-2.5 text-xs font-bold text-navy hover:brightness-110 disabled:opacity-60"
            >
              {simulating ? "Simulating…" : "Run Isolated Simulation"}
            </button>
          </div>
        </div>

        {simResult && (
          <div className="mt-4 rounded-xl border border-amberwarn/40 bg-amberwarn/10 p-3 text-xs">
            <strong>Simulation Result:</strong> Status <StatusBadge status={simResult.connection.status} /> · Slack{" "}
            <span className="font-mono">{simResult.connection.worst_slack_minutes}m to +{simResult.connection.best_slack_minutes}m</span> ·{" "}
            {simResult.recovery.feasible_count} feasible alternative(s) · Action: <strong>{simResult.waitwise.action}</strong>
          </div>
        )}
      </SectionCard>

      {/* Filter Tabs */}
      <div className="flex flex-wrap gap-2">
        {(["balanced", "fastest", "cheapest", "fewest_transfers"] as const).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
              filter === f ? "bg-electric text-white" : "border border-[var(--border)] bg-[var(--surface)] hover:bg-white/5"
            }`}
          >
            {f.replaceAll("_", " ").toUpperCase()}
          </button>
        ))}
      </div>

      {/* Feasible Alternatives */}
      {ordered.length === 0 ? (
        <SectionCard title="Stranded Passenger Mode (RescueKit)" right={<LifeBuoy className="h-5 w-5 text-coralrisk" />}>
          <p className="text-sm font-semibold text-coralrisk">
            No recovery alternative currently passes all hard reachability, budget, accessibility, and deadline checks.
          </p>
          <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-xs text-slate-600 dark:text-mist">
            <li>Contact official railway/airline station helpdesk for verified live re-accommodation.</li>
            <li>Keep your original ticket until any replacement seat is explicitly confirmed.</li>
            <li>Open YatraSaathi to draft a family & hotel late-arrival message (never auto-sent).</li>
          </ol>
        </SectionCard>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {ordered.map((c) => {
            const isApproved = journey.approved_recovery_id === c.id && !simResult;
            const needsAck = c.dimensions.booking_availability === "REQUIRES_VERIFICATION";
            return (
              <SectionCard
                key={c.id}
                title={c.title}
                subtitle={`${c.origin_code} → ${c.destination_code} · ${c.mode.toUpperCase()} ${c.service_id}`}
                right={
                  <div className="flex items-center gap-1.5">
                    {c.id === pickId && <StatusBadge status={`TOP ${filter}`} />}
                    <DataModeChip mode={c.data_mode} />
                  </div>
                }
              >
                <div className="grid grid-cols-3 gap-2 rounded-xl bg-[var(--bg)] p-3 text-xs">
                  <div>
                    <div className="text-[10px] text-mist">Dep → Arr</div>
                    <div className="font-mono font-semibold">{formatLocalTime(c.departure)}</div>
                    <div className="font-mono text-frost">{formatLocalTime(c.arrival)}</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-mist">Est. Total</div>
                    <div className="font-mono text-sm font-bold">{c.estimated_cost} {c.currency}</div>
                    <div className="text-[10px] text-mist">+{c.additional_cost} extra</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-mist">Last Safe Switch</div>
                    <div className="font-mono text-sm font-bold text-amberwarn">{c.minutes_to_last_safe_switch}m</div>
                    <div className="text-[10px] text-mist">Score: {c.score}</div>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {Object.entries(c.dimensions).map(([k, v]) => (
                    <span key={k} className="rounded-md border border-[var(--border)] px-2 py-0.5 text-[10px] font-mono">
                      {k.split("_")[0]}: {v}
                    </span>
                  ))}
                </div>

                {c.notes && <p className="mt-2.5 text-[11px] text-slate-500 dark:text-mist/80">{c.notes}</p>}

                <div className="mt-4 flex items-center justify-between gap-2">
                  <span className="text-[11px] text-mist">
                    {c.accessibility_friendly ? "♿ Accessible" : "⚠ Stairs/limited access"} · {c.transfers} transfer(s)
                  </span>
                  {isApproved ? (
                    <span className="inline-flex items-center gap-1 rounded-lg bg-glacier/20 px-3 py-1.5 text-xs font-bold text-glacier">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Saved Conditional Plan
                    </span>
                  ) : (
                    <button
                      disabled={Boolean(simResult)}
                      onClick={() => approveCandidate(c.id, needsAck)}
                      className="rounded-lg bg-glacier px-3.5 py-1.5 text-xs font-bold text-navy hover:brightness-110 disabled:opacity-40"
                    >
                      {needsAck ? "Acknowledge & Save Plan" : "Approve Conditional Plan"}
                    </button>
                  )}
                </div>
              </SectionCard>
            );
          })}
        </div>
      )}

      {/* RescueKit — always available passenger assistance */}
      {assessment.rescue_kit && (
        <SectionCard
          title="RescueKit — Passenger Assistance"
          subtitle={assessment.rescue_kit.label}
          right={<StatusBadge status={assessment.rescue_kit.passenger_tags.length ? assessment.rescue_kit.passenger_tags.join(" · ").toUpperCase() : "STANDARD"} />}
        >
          {assessment.rescue_kit.deadline_warnings.length > 0 && (
            <div className="mb-3 rounded-xl border border-amberwarn/40 bg-amberwarn/10 p-3 text-xs text-amberwarn">
              {assessment.rescue_kit.deadline_warnings.join(" · ")}
            </div>
          )}
          <div className="grid gap-2.5 md:grid-cols-2">
            {assessment.rescue_kit.actions.map((a) => (
              <div key={a.id} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                <div className="font-bold">{a.title}</div>
                <p className="mt-1 text-[11px] text-mist">{a.detail}</p>
                {a.link && (
                  <a href={a.link} target="_blank" rel="noopener noreferrer" className="mt-1.5 inline-block text-[11px] font-bold text-electric underline dark:text-frost">
                    {a.link_label || a.link} →
                  </a>
                )}
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* Rejected Alternatives */}
      {activeData.recovery.rejected.length > 0 && (
        <SectionCard
          title="Rejected Alternatives (RecoveryFeasibility Guardian)"
          subtitle="Explicitly disqualified candidates with hard-constraint audit reasons"
        >
          <div className="space-y-2.5">
            {activeData.recovery.rejected.map((c) => (
              <div key={c.id} className="rounded-xl border border-coralrisk/30 bg-coralrisk/5 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 text-xs font-bold">
                    <XCircle className="h-4 w-4 text-coralrisk" />
                    {c.title}
                  </span>
                  <span className="font-mono text-[11px] text-mist">{c.estimated_cost} {c.currency}</span>
                </div>
                <ul className="mt-1.5 list-disc pl-5 text-[11px] text-coralrisk">
                  {c.rejection_reasons.map((r, i) => <li key={i}>{r}</li>)}
                </ul>
              </div>
            ))}
          </div>
        </SectionCard>
      )}
    </div>
  );
}
