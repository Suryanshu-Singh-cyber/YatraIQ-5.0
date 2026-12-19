"use client";

import React, { useEffect } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useYatraStore } from "@/lib/store";
import { formatLocalTime } from "@/lib/api";
import { DataModeChip, SectionCard, StatusBadge } from "@/components/Badges";
import { PageIntro, Reveal } from "@/components/ui/Premium";

export default function IntelligencePage() {
  const { journey, assessment, refreshActive } = useYatraStore();

  useEffect(() => {
    if (!assessment) refreshActive();
  }, [assessment, refreshActive]);

  if (!journey || !assessment) {
    return <div className="h-64 animate-pulse rounded-2xl bg-[var(--surface)]" />;
  }

  const decay = assessment.option_decay;
  const sig = assessment.signal_trust;
  const ww = assessment.waitwise;

  return (
    <div className="space-y-6">
      <Reveal>
        <PageIntro
          eyebrow="Decision intelligence"
          title="Decision Intelligence"
          description="OptionDecay, Last Safe Switch, WaitWise, SignalTrust, Adaptive Plan Ladder & FogShield — live from the canonical engine."
          right={<DataModeChip mode={assessment.data_mode} />}
        />
      </Reveal>

      {/* Flagship OptionDecay Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard
          title="OptionDecay — Remaining Feasible Choices"
          subtitle={decay.summary}
          right={
            decay.first_cost_jump ? (
              <StatusBadge status={`+${decay.first_cost_jump.extra_cost} ${decay.first_cost_jump.currency} AT +${decay.first_cost_jump.at_offset_minutes}M`} />
            ) : (
              <StatusBadge status="COST_STABLE" />
            )
          }
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={decay.points}>
                <defs>
                  <linearGradient id="decayFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#56C7C5" stopOpacity={0.5} />
                    <stop offset="95%" stopColor="#56C7C5" stopOpacity={0.05} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(197,206,216,0.18)" />
                <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0B1220",
                    borderColor: "#203b5a",
                    borderRadius: "10px",
                    color: "#F4F8FC",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="stepAfter"
                  dataKey="remaining_count"
                  name="Feasible Options"
                  stroke="#56C7C5"
                  strokeWidth={2.5}
                  fill="url(#decayFill)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>

        <SectionCard
          title="Waiting Cost Penalty"
          subtitle={`Cheapest remaining conditional backup (${assessment.currency}) if you delay switching`}
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={decay.points}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(197,206,216,0.18)" />
                <XAxis dataKey="label" tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0B1220",
                    borderColor: "#203b5a",
                    borderRadius: "10px",
                    color: "#F4F8FC",
                    fontSize: "12px",
                  }}
                />
                <Bar
                  dataKey="cheapest_remaining_cost"
                  name={`Cheapest Option (${assessment.currency})`}
                  fill="#4F8CFF"
                  radius={[6, 6, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      </div>

      {/* WaitWise & SignalTrust */}
      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard title="WaitWise Recommendation" subtitle="Reasons and exact conditions that would flip this advice" right={<StatusBadge status={ww.action} />}>
          <p className="text-sm font-bold">{ww.headline}</p>
          <div className="mt-3 space-y-1.5">
            <div className="text-[11px] font-bold uppercase tracking-wider text-glacier">Supporting Reasons</div>
            <ul className="list-disc space-y-1 pl-4 text-xs text-slate-600 dark:text-mist">
              {ww.reasons.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </div>
          <div className="mt-3 space-y-1.5">
            <div className="text-[11px] font-bold uppercase tracking-wider text-amberwarn">What Would Change This?</div>
            <ul className="list-disc space-y-1 pl-4 text-xs text-slate-600 dark:text-mist">
              {ww.flip_conditions.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          </div>
        </SectionCard>

        <SectionCard
          title="SignalTrust Evidence Panel"
          subtitle={`Envelope: ${formatLocalTime(assessment.connection.earliest_arrival)} → ${formatLocalTime(assessment.connection.latest_arrival)}`}
          right={<StatusBadge status={sig.trust_label} />}
        >
          <div className="mb-3 grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-[var(--bg)] p-2.5">
              <div className="text-lg font-extrabold font-mono">{sig.fresh_source_count}</div>
              <div className="text-[10px] text-mist">Fresh</div>
            </div>
            <div className="rounded-xl bg-[var(--bg)] p-2.5">
              <div className="text-lg font-extrabold font-mono">{sig.conflict_spread_minutes}m</div>
              <div className="text-[10px] text-mist">Spread</div>
            </div>
            <div className="rounded-xl bg-[var(--bg)] p-2.5">
              <div className="text-lg font-extrabold font-mono">{sig.duplicate_count}</div>
              <div className="text-[10px] text-mist">Dup Filtered</div>
            </div>
          </div>
          <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
            {sig.evidence.map((e) => (
              <div key={e.id} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-2.5 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold">{e.source_id}</span>
                  <DataModeChip mode={e.data_mode} />
                </div>
                <div className="mt-1 text-[11px] text-slate-500 dark:text-mist/85">
                  ETA: {formatLocalTime(e.eta)} · {e.platform_or_gate || "no platform"} · Age: {e.age_minutes}m
                </div>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>

      {/* Regret Analysis */}
      {assessment.regret && (
        <SectionCard
          title="Regret Analysis — Switch Now vs Wait vs Continue"
          subtitle={`${assessment.regret.label} · ${assessment.regret.conclusion}`}
          right={<StatusBadge status="COUNTERFACTUAL_ESTIMATE" />}
        >
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
            {assessment.regret.actions.map((a) => (
              <div key={a.id} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-4 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-extrabold">{a.label}</span>
                  <span className="font-mono text-[10px] text-mist">wait {a.wait_minutes}m</span>
                </div>
                <div className="mt-2 space-y-1 text-[11px] text-mist">
                  <p>Feasible options: <span className="font-mono font-bold text-frost">{a.feasible_options}</span></p>
                  <p>Cheapest: <span className="font-mono font-bold text-frost">{a.cheapest_cost != null ? `${a.cheapest_cost} ${a.currency}` : "None"}</span></p>
                  <p>Latest decision: <span className="font-mono font-bold text-amberwarn">{a.latest_decision_minutes != null ? `${a.latest_decision_minutes}m` : "n/a"}</span></p>
                  <p>Uncertainty: {a.information_uncertainty}</p>
                  <p>{a.deadline_consequence}</p>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-4 h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={assessment.regret.wait_curve}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(197,206,216,0.18)" />
                <XAxis dataKey="offset_minutes" tickFormatter={(v) => `+${v}m`} tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fill: "#94a3b8", fontSize: 12 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0B1220", borderColor: "#203b5a", borderRadius: "10px", color: "#F4F8FC", fontSize: "12px" }}
                />
                <Bar dataKey="feasible_options" name="Feasible options if waiting" fill="#F2B84B" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-[11px] text-mist">
            Counterfactual estimates come from the same assessment engine. They are not observed outcomes.
          </p>
        </SectionCard>
      )}

      {/* Adaptive Plan Ladder */}
      <SectionCard title="Adaptive Plan Ladder (A / B / C / D)" subtitle="Layered conditional strategies with activation rules and checklists">
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          {assessment.plan_ladder.map((p) => (
            <div key={p.plan} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wider text-glacier">{p.plan}</span>
                <StatusBadge status={p.status} />
              </div>
              <h4 className="mt-1.5 text-sm font-bold">{p.title}</h4>
              <p className="mt-1 text-[11px] text-slate-500 dark:text-mist/80">{p.activation_condition}</p>
              {p.estimated_cost != null && (
                <div className="mt-2 font-mono text-xs font-semibold text-frost">
                  Est: {p.estimated_cost} {p.currency}
                </div>
              )}
              <ul className="mt-2.5 list-disc space-y-1 pl-4 text-[11px] text-slate-600 dark:text-mist/85">
                {p.checklist.map((item, i) => <li key={i}>{item}</li>)}
              </ul>
            </div>
          ))}
        </div>
      </SectionCard>

      {/* FogShield Shared Exposure Matrix */}
      <SectionCard
        title="FogShield — Correlated Weather Robustness"
        subtitle={`${assessment.fogshield.label} · Primary corridor: ${assessment.fogshield.primary_corridor}`}
        right={assessment.fogshield.shared_exposure_warning ? <StatusBadge status="SHARED_EXPOSURE_WARNING" /> : undefined}
      >
        <div className="overflow-x-auto">
          <table className="w-full min-w-[600px] text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border)] text-slate-500 dark:text-mist">
                <th className="py-2 pr-3">Candidate</th>
                <th className="py-2 pr-3">Corridor</th>
                <th className="py-2 pr-3">Shared?</th>
                <th className="py-2 pr-3">Pass Count</th>
                <th className="py-2">Scenarios</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {assessment.fogshield.matrix.map((row) => (
                <tr key={row.id}>
                  <td className="py-2.5 pr-3 font-semibold">{row.title}</td>
                  <td className="py-2.5 pr-3 font-mono text-[11px]">{row.weather_corridor}</td>
                  <td className="py-2.5 pr-3">
                    <span className={row.shares_primary_corridor ? "text-amberwarn font-semibold" : "text-glacier font-semibold"}>
                      {row.shares_primary_corridor ? "Correlated" : "Independent"}
                    </span>
                  </td>
                  <td className="py-2.5 pr-3 font-mono">{row.scenarios_passed}/{row.scenarios_total}</td>
                  <td className="py-2.5 flex flex-wrap gap-1.5">
                    {row.outcomes.map((o) => (
                      <span
                        key={o.scenario}
                        className={`rounded-md px-2 py-0.5 text-[10px] font-semibold ${
                          o.feasible ? "bg-glacier/15 text-glacier" : "bg-coralrisk/15 text-coralrisk"
                        }`}
                      >
                        {o.scenario.split(" ")[0]}: {o.feasible ? "OK" : "FAIL"}
                      </span>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
