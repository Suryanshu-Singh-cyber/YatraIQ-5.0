"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, ChevronLeft, ChevronRight, RotateCcw, Trophy } from "lucide-react";
import { api, formatLocalTime } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { SectionCard, StatusBadge } from "@/components/Badges";
import { PageIntro, Reveal } from "@/components/ui/Premium";

const STEPS = [
  {
    title: "1. Load the winter rail journey",
    detail: "Lucknow → Kanpur → New Delhi with an important arrival deadline. Synthetic demo data (SIMULATED).",
    action: "load" as const,
    link: null as string | null,
    linkLabel: null as string | null,
  },
  {
    title: "2. Inject conflicting delay evidence",
    detail: "Adds a +34 min delay and platform change observation so connection feasibility becomes uncertain.",
    action: "inject" as const,
    link: null,
    linkLabel: null,
  },
  {
    title: "3. Upload a sample announcement image",
    detail: "Open Smart Capture and upload fixtures/sample_train_announcement.png (or any announcement image).",
    action: null,
    link: "/capture",
    linkLabel: "Open Smart Capture",
  },
  {
    title: "4. OCR extracts platform change and delay",
    detail: "Server Tesseract runs when available; otherwise the browser runs genuine tesseract.js OCR. No preloaded answer.",
    action: null,
    link: "/capture",
    linkLabel: "Go to OCR",
  },
  {
    title: "5. Passenger reviews and confirms the observation",
    detail: "Nothing changes until you press Confirm & Recalculate. Then review the before/after status.",
    action: null,
    link: "/capture",
    linkLabel: "Review & Confirm",
  },
  {
    title: "6. Risk assessment changes",
    detail: "The canonical engine recomputes connection status, slack bounds, alerts, and the recommendation.",
    action: null,
    link: "/command",
    linkLabel: "Open Command Centre",
  },
  {
    title: "7. OptionDecay and Last Safe Switch",
    detail: "See when each backup expires and how waiting changes the cheapest remaining option.",
    action: null,
    link: "/intelligence",
    linkLabel: "Open Decision IQ",
  },
  {
    title: "8. RecoveryIQ compares alternatives",
    detail: "Feasible options are ranked; rejected options show hard-constraint reasons.",
    action: null,
    link: "/recovery",
    linkLabel: "Open Recovery",
  },
  {
    title: "9. DecisionTwin simulates waiting or switching",
    detail: "Run an isolated what-if simulation without mutating the active journey.",
    action: null,
    link: "/recovery",
    linkLabel: "Open DecisionTwin",
  },
  {
    title: "10. Ask YatraSaathi a spoken Hindi question",
    detail: "Use the microphone button: \"क्या मेरी अगली ट्रेन छूट जाएगी?\" — reply is grounded in engine tools.",
    action: null,
    link: "/assistant",
    linkLabel: "Open YatraSaathi",
  },
  {
    title: "11. Select a recovery plan and prepare a family update",
    detail: "Save a conditional plan (no real booking). Create a read-only Journey Circle link in My Trips.",
    action: null,
    link: "/trips",
    linkLabel: "Open Journey Circle",
  },
  {
    title: "12. Intelligence Lab shows real evidence",
    detail: "System status, pytest count, benchmark, SAM evidence, and Strands agent status.",
    action: null,
    link: "/lab",
    linkLabel: "Open Intelligence Lab",
  },
];

export default function GuidedDemoPage() {
  const { journey, assessment, refreshActive, resetDemo, setActiveJourneyId, setToast } = useYatraStore();
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!journey) refreshActive();
  }, [journey, refreshActive]);

  const current = STEPS[step];

  const runStep = async () => {
    if (current.action === "load") {
      setBusy(true);
      try {
        await setActiveJourneyId("demo-in-winter-rail");
        await refreshActive();
        setToast("Loaded Lucknow → Kanpur → New Delhi winter demo.", "success");
      } finally {
        setBusy(false);
      }
    } else if (current.action === "inject") {
      if (!journey) return;
      setBusy(true);
      try {
        await api.injectConflictDemo(journey.id);
        await refreshActive();
        setToast("Conflict injected and assessment recalculated.", "warn");
      } catch (e: any) {
        setToast(e.message, "error");
      } finally {
        setBusy(false);
      }
    }
  };

  const handleReset = async () => {
    setBusy(true);
    try {
      await resetDemo();
      setStep(0);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <Reveal>
        <PageIntro
          eyebrow="Guided judge demo"
          title="One-Click Winter Rescue Demo"
          description="A reproducible 12-step walkthrough on the Lucknow–Kanpur–New Delhi winter journey. Reset affects only the synthetic demo journeys."
          right={
            <button onClick={handleReset} disabled={busy} className="btn btn-outline px-3 py-2 text-xs">
              <RotateCcw className="h-3.5 w-3.5" /> Reset demo
            </button>
          }
        />
      </Reveal>

      <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <SectionCard title={current.title} subtitle={current.detail} right={<StatusBadge status={`STEP ${step + 1}/${STEPS.length}`} />}>
          <div className="flex flex-wrap gap-2">
            {current.action && (
              <button onClick={runStep} disabled={busy} className="btn btn-primary px-4 py-2 text-xs">
                {busy ? "Working…" : current.action === "load" ? "Load Demo Journey" : "Inject Conflict & Recalculate"}
              </button>
            )}
            {current.link && (
              <Link href={current.link} className="btn btn-primary px-4 py-2 text-xs">
                {current.linkLabel} <ChevronRight className="h-3.5 w-3.5" />
              </Link>
            )}
          </div>

          <div className="mt-5 flex items-center justify-between gap-2">
            <button
              onClick={() => setStep((s) => Math.max(0, s - 1))}
              disabled={step === 0}
              className="btn btn-outline px-3 py-1.5 text-xs disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" /> Back
            </button>
            <div className="flex flex-wrap justify-center gap-1">
              {STEPS.map((_, i) => (
                <button
                  key={i}
                  onClick={() => setStep(i)}
                  aria-label={`Go to step ${i + 1}`}
                  className={`h-2 w-2 rounded-full transition ${i === step ? "bg-glacier" : i < step ? "bg-glacier/50" : "bg-mist/30"}`}
                />
              ))}
            </div>
            <button
              onClick={() => setStep((s) => Math.min(STEPS.length - 1, s + 1))}
              disabled={step === STEPS.length - 1}
              className="btn btn-outline px-3 py-1.5 text-xs disabled:opacity-40"
            >
              Next <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </SectionCard>

        <SectionCard title="Live journey snapshot" subtitle="Real current state from the canonical engine">
          {!journey || !assessment ? (
            <p className="text-xs text-mist">Click “Load Demo Journey” to start.</p>
          ) : (
            <div className="space-y-1.5 text-xs text-mist">
              <div className="font-bold text-[var(--text)]">{journey.name}</div>
              <div>Revision: <span className="font-mono font-bold text-frost">Rev {journey.revision}</span></div>
              <div className="flex items-center gap-1.5">Connection: <StatusBadge status={assessment.connection.status} /></div>
              <div>Action: <span className="font-semibold text-[var(--text)]">{assessment.waitwise.action}</span></div>
              <div>Best slack: <span className="font-mono">{assessment.connection.best_slack_minutes}m</span> · Worst: <span className="font-mono">{assessment.connection.worst_slack_minutes}m</span></div>
              <div>Feasible alternatives: <span className="font-mono font-bold">{assessment.recovery.feasible_count}</span></div>
              <div>Arrival envelope: {formatLocalTime(assessment.connection.earliest_arrival)} → {formatLocalTime(assessment.connection.latest_arrival)}</div>
              {assessment.regret && <div className="pt-1 text-[11px] text-amberwarn">{assessment.regret.conclusion}</div>}
            </div>
          )}
        </SectionCard>
      </div>

      <SectionCard title="All 12 steps" subtitle="Click a step to jump to it">
        <div className="grid gap-2 md:grid-cols-2">
          {STEPS.map((s, i) => (
            <button
              key={s.title}
              onClick={() => setStep(i)}
              className={`rounded-xl border p-3 text-left text-xs transition ${
                i === step ? "border-glacier bg-glacier/10" : "border-[var(--border)] bg-[var(--bg)] hover:border-glacier/50"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold">{s.title}</span>
                {i < step ? <CheckCircle2 className="h-4 w-4 text-glacier" /> : i === STEPS.length - 1 ? <Trophy className="h-4 w-4 text-amberwarn" /> : null}
              </div>
              <p className="mt-1 text-[11px] text-mist">{s.detail}</p>
            </button>
          ))}
        </div>
      </SectionCard>
    </div>
  );
}
