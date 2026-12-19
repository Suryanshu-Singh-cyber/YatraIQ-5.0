"use client";

import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Play, RefreshCw } from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { SectionCard, StatusBadge } from "@/components/Badges";
import { PageIntro, Reveal } from "@/components/ui/Premium";

export default function LabPage() {
  const { journey, history, alerts, refreshActive, setToast } = useYatraStore();
  const [sys, setSys] = useState<any>(null);
  const [stress, setStress] = useState<any>(null);
  const [runningBench, setRunningBench] = useState(false);

  const loadStatus = () => api.systemStatus().then(setSys).catch(() => {});

  useEffect(() => {
    loadStatus();
    if (!journey) refreshActive();
  }, [journey, refreshActive]);

  const handleRunBenchmark = async () => {
    setRunningBench(true);
    try {
      await api.runBenchmark();
      await loadStatus();
      setToast("Executed live deterministic benchmark against point-ETA baseline.", "success");
    } catch (e: any) {
      setToast(e.message, "error");
    } finally {
      setRunningBench(false);
    }
  };

  const handleStressTest = async () => {
    if (!journey) return;
    try {
      const res = await api.stressTest(journey.id);
      setStress(res);
      setToast("Pre-departure resilience stress test complete.", "info");
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  const bench = sys?.benchmark;
  const chartData = bench
    ? [
        {
          metric: "Invalid Rec. % (lower better)",
          Baseline: bench.baseline_point_eta.invalid_recommendation_rate_pct,
          YatraIQ: bench.yatraiq_5.invalid_recommendation_rate_pct,
        },
        {
          metric: "Evidence Trace % (higher better)",
          Baseline: bench.baseline_point_eta.evidence_traceability_pct ?? 0,
          YatraIQ: bench.yatraiq_5.evidence_traceability_pct,
        },
        {
          metric: "Uncertain Cases %",
          Baseline: 0,
          YatraIQ: bench.yatraiq_5.uncertain_rate_pct ?? 0,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <Reveal>
        <PageIntro
          eyebrow="Intelligence lab"
          title="Intelligence Lab — Verification & Proof"
          description="Real executed test metrics, AWS/Ollama/OCR status, Evidence Ledger, and point-ETA baseline benchmark."
          right={
            <div className="flex gap-2">
              <button
                onClick={handleRunBenchmark}
                disabled={runningBench}
                className="inline-flex items-center gap-1.5 rounded-xl bg-glacier px-4 py-2 text-xs font-bold text-navy hover:brightness-110 disabled:opacity-60"
              >
                <Play className="h-3.5 w-3.5" />
                {runningBench ? "Running…" : "Re-run Benchmark"}
              </button>
              <button
                onClick={loadStatus}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border)] px-3 py-2 text-xs font-semibold hover:bg-white/5"
              >
                <RefreshCw className="h-3.5 w-3.5" /> Refresh
              </button>
            </div>
          }
        />
      </Reveal>
      {/* System Health Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <SectionCard title="API Health">
          <StatusBadge status={sys?.api?.status || "loading"} />
          <p className="mt-2 text-[11px] text-mist">Journeys loaded: {sys?.journeys_count ?? "—"}</p>
        </SectionCard>
        <SectionCard title="Automated Pytest Suite">
          <div className="text-2xl font-extrabold font-mono text-glacier">
            {sys?.tests ? `${sys.tests.passed}/${sys.tests.total}` : "Pending"}
          </div>
          <p className="mt-1 text-[11px] text-mist">
            {sys?.tests ? `${sys.tests.failed} failed · real test_results.json` : "Run scripts/run_tests.py"}
          </p>
        </SectionCard>
        <SectionCard title="Strands Agents + Ollama">
          <StatusBadge status={sys?.ai?.strands_active ? "STRANDS_AGENT_LOCAL" : sys?.ai?.mode || "checking"} />
          <p className="mt-2 text-[11px] text-mist">{sys?.ai?.strands_note || sys?.ai?.ollama?.note || "—"}</p>
          <p className="mt-1 text-[10px] text-mist/80">SDK installed: {sys?.ai?.strands_package_installed ? "yes" : "no"} · Provider: {sys?.ai?.strands_model_provider || "not active"}</p>
        </SectionCard>
        <SectionCard title="OCR (AnnouncementLens)">
          <StatusBadge status={sys?.ocr?.mode || "checking"} />
          <p className="mt-2 text-[11px] text-mist">{sys?.ocr?.note || "—"}</p>
          <p className="mt-1 text-[10px] text-mist/80">Fallback: {sys?.ocr?.browser_ocr_fallback || "tesseract.js"} in-browser OCR</p>
        </SectionCard>
      </div>

      {/* Benchmark Comparison */}
      {bench && (
        <SectionCard
          title="Real Executed Benchmark: Point-ETA Baseline vs YatraIQ 5.0"
          subtitle={`${bench.label} · ${bench.scenarios_count} scenarios · Avg decision latency: ${bench.yatraiq_5.avg_decision_latency_ms} ms · Duplicate alerts: ${bench.yatraiq_5.duplicate_alert_count} · Missed viable opportunities: ${bench.yatraiq_5.missed_viable_opportunities ?? "n/a"} · Decision-window accuracy: ${bench.yatraiq_5.decision_window_accuracy_pct ?? "n/a"}%`}
        >
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(197,206,216,0.18)" />
                <XAxis dataKey="metric" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0B1220",
                    borderColor: "#203b5a",
                    borderRadius: "10px",
                    color: "#F4F8FC",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="Baseline" name="Point-ETA Baseline" fill="#F07870" radius={[6, 6, 0, 0]} />
                <Bar dataKey="YatraIQ" name="YatraIQ 5.0" fill="#56C7C5" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </SectionCard>
      )}

      {/* Pre-departure Stress Test */}
      <SectionCard
        title="Resilience Stress Test"
        subtitle="Test the active journey against 6 deterministic disruption profiles"
        right={
          <button onClick={handleStressTest} className="rounded-lg border border-glacier/50 px-3 py-1.5 text-xs font-semibold text-glacier hover:bg-glacier/15">
            Run Stress Test
          </button>
        }
      >
        {!stress ? (
          <p className="text-xs text-mist">Click &ldquo;Run Stress Test&rdquo; to evaluate fragile connections before departure.</p>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-xs">
              <span>Rating:</span> <StatusBadge status={stress.resilience_rating} />
              <span className="font-mono text-mist">({stress.fragile_cases}/{stress.cases_tested} fragile)</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[540px] text-left text-xs">
                <thead>
                  <tr className="border-b border-[var(--border)] text-mist">
                    <th className="py-1.5">Scenario</th>
                    <th className="py-1.5">Connection</th>
                    <th className="py-1.5">Worst Slack</th>
                    <th className="py-1.5">Feasible Backups</th>
                    <th className="py-1.5">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {stress.results.map((r: any) => (
                    <tr key={r.case}>
                      <td className="py-2 font-semibold">{r.case}</td>
                      <td className="py-2"><StatusBadge status={r.connection_status} /></td>
                      <td className="py-2 font-mono">{r.worst_slack_minutes}m</td>
                      <td className="py-2 font-mono">{r.feasible_alternatives}</td>
                      <td className="py-2 text-[11px]">{r.action}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </SectionCard>

      {/* AWS Service Status */}
      <SectionCard
        title="AWS Integration Status"
        subtitle={`SAM CLI: ${sys?.aws?.sam_cli_installed ? "Installed" : "Missing"} · Docker: ${sys?.aws?.docker_installed ? "Installed" : "Missing"} · AWS_MODE: ${sys?.aws?.aws_mode_enabled ? "ON" : "LOCAL_ONLY"}`}
      >
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {(sys?.aws?.services || []).map((s: any) => (
            <div key={s.name} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold">{s.name}</span>
                <StatusBadge status={s.status} />
              </div>
              <p className="mt-1 text-[11px] text-mist">{s.detail}</p>
            </div>
          ))}
        </div>
      </SectionCard>

      {/* Decision Evidence Ledger */}
      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard title="Decision Evidence Ledger" subtitle="Persisted revision audit trail">
          <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
            {history.map((h: any) => (
              <div key={h.id} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-glacier">Rev {h.revision}</span>
                  <StatusBadge status={h.connection_status} />
                </div>
                <p className="mt-1 text-[11px]">{h.summary}</p>
                <p className="mt-0.5 text-[10px] text-mist">{h.what_changed}</p>
              </div>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="AlertBrain Audit History" subtitle="Deduplicated alerts stored locally">
          <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
            {alerts.map((a: any) => (
              <div key={a.id} className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold">{a.title}</span>
                  <StatusBadge status={a.severity} />
                </div>
                <p className="mt-1 text-[11px] text-mist">{a.message}</p>
              </div>
            ))}
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
