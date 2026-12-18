"use client";

import React, { useEffect, useState } from "react";
import { Camera, CheckCircle2, FileText, UploadCloud } from "lucide-react";
import { API_BASE, api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { DataModeChip, SectionCard, StatusBadge } from "@/components/Badges";

export default function SmartCapturePage() {
  const { journey, refreshActive, setToast } = useYatraStore();
  const [ocrStatus, setOcrStatus] = useState<any>(null);
  const [rawText, setRawText] = useState("TRAIN 12419 AT CNB PF 9 DELAYED BY 35 MIN ETA 07:50 DATE 2026-01-15");
  const [parsed, setParsed] = useState<any>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(`${API_BASE}/api/fixtures/sample-image/train`);
  const [submitting, setSubmitting] = useState(false);

  // Confirmation form state
  const [serviceId, setServiceId] = useState("");
  const [stationCode, setStationCode] = useState("");
  const [platform, setPlatform] = useState("");
  const [delayMin, setDelayMin] = useState("");
  const [statusVal, setStatusVal] = useState("DELAYED");

  useEffect(() => {
    api.ocrStatus().then(setOcrStatus).catch(() => {});
  }, []);

  const populateFields = (p: any) => {
    setParsed(p);
    if (p?.extracted) {
      setServiceId(p.extracted.service_id || "");
      setStationCode(p.extracted.station_or_airport_code || "");
      setPlatform(p.extracted.platform_or_gate || "");
      setDelayMin(p.extracted.delay_minutes != null ? String(p.extracted.delay_minutes) : "");
      setStatusVal(p.extracted.status || "DELAYED");
    }
  };

  const handleParseText = async () => {
    try {
      const p = await api.ocrParseText(rawText, journey?.id);
      populateFields(p);
      setToast("Extracted structured announcement fields. Please review & confirm.", "info");
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setPreviewUrl(URL.createObjectURL(file));
    try {
      const res = await api.ocrExtractImage(file, journey?.id, rawText);
      if (res.extracted_text) setRawText(res.extracted_text);
      if (res.parsed) populateFields(res.parsed);
      setToast(
        res.ocr_used ? "Tesseract OCR extraction complete." : res.notice || "Using typed announcement fallback.",
        res.ocr_used ? "success" : "warn"
      );
    } catch (err: any) {
      setToast(err.message, "error");
    }
  };

  const handleConfirmObservation = async () => {
    if (!journey) return;
    setSubmitting(true);
    try {
      const res = await api.addObservation(journey.id, {
        service_id: serviceId,
        station_or_airport_code: stationCode || null,
        platform_or_gate: platform || null,
        delay_minutes: delayMin ? Number(delayMin) : null,
        status: statusVal,
        source_id: "smart-capture-confirmed",
        source_type: "PASSENGER_OCR",
        raw_text: rawText,
        confirmed_by_user: true,
        data_mode: "PASSENGER_OBSERVED",
      });
      await refreshActive();
      setToast(
        `Confirmed! Active journey moved to Rev ${res.revision} (${res.previous_status} → ${res.assessment.connection.status}).`,
        "success"
      );
    } catch (e: any) {
      setToast(e.message, "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight">Smart Capture — AnnouncementLens 2.0</h1>
          <p className="text-xs text-slate-500 dark:text-mist/80">
            Upload a board/ticket photo or type an announcement. Only user-confirmed valid observations update the active journey.
          </p>
        </div>
        {ocrStatus && <StatusBadge status={ocrStatus.mode} />}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Left: Input & Preview */}
        <SectionCard
          title="1. Capture or Load Sample Board"
          subtitle={ocrStatus?.note || "Checking OCR availability…"}
          right={<Camera className="h-4 w-4 text-glacier" />}
        >
          <div className="mb-3 flex flex-wrap gap-2">
            <button
              onClick={() => {
                setPreviewUrl(`${API_BASE}/api/fixtures/sample-image/train`);
                setRawText("TRAIN 12419 AT CNB PF 9 DELAYED BY 35 MIN ETA 07:50 DATE 2026-01-15");
              }}
              className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-semibold hover:border-glacier"
            >
              Load Sample Train Board
            </button>
            <button
              onClick={() => {
                setPreviewUrl(`${API_BASE}/api/fixtures/sample-image/flight`);
                setRawText("FLIGHT LH903 AT FRA GATE B48 DELAYED BY 45 MIN ETA 11:55 DATE 2026-01-18");
              }}
              className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-semibold hover:border-electric"
            >
              Load Sample Flight Gate Board
            </button>
          </div>

          {previewUrl && (
            <div className="mb-3 overflow-hidden rounded-xl border border-[var(--border)] bg-navy">
              <img src={previewUrl} alt="Announcement board preview" className="w-full object-contain" />
            </div>
          )}

          <label className="mb-3 flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-glacier/50 bg-glacier/5 px-4 py-3 text-xs font-semibold text-glacier hover:bg-glacier/10">
            <UploadCloud className="h-4 w-4" />
            Upload Announcement / Ticket Image (PNG, JPG, WEBP)
            <input type="file" accept="image/*" onChange={handleFileUpload} className="hidden" />
          </label>

          <label className="block text-xs font-semibold">
            Announcement Text (OCR output or typed fallback)
            <textarea
              rows={3}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 font-mono text-xs outline-none focus:border-glacier"
            />
          </label>

          <button
            onClick={handleParseText}
            className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-electric px-4 py-2.5 text-xs font-bold text-white hover:brightness-110"
          >
            <FileText className="h-4 w-4" />
            Extract Structured Fields
          </button>
        </SectionCard>

        {/* Right: Structured Extraction & Confirmation Gate */}
        <SectionCard
          title="2. Review & Confirm Observation"
          subtitle="Never auto-mutates your journey until explicitly confirmed"
          right={<DataModeChip mode="PASSENGER_OBSERVED" />}
        >
          {parsed && (
            <div className={`mb-4 rounded-xl border p-3 text-xs ${parsed.relevant ? "border-glacier/40 bg-glacier/10" : "border-coralrisk/40 bg-coralrisk/10"}`}>
              <div className="flex items-center justify-between font-bold">
                <span>{parsed.relevant ? "Valid Transport Announcement" : "Irrelevant / Unmatched"}</span>
                <StatusBadge status={parsed.matched_leg_id ? "MATCHED_LEG" : "CHECK_LEG"} />
              </div>
              <p className="mt-1 text-[11px]">{parsed.match_note}</p>
              {parsed.unknown_fields?.length > 0 && (
                <p className="mt-1 text-[10px] text-mist">
                  Unknown (not invented): {parsed.unknown_fields.join(", ")}
                </p>
              )}
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-xs">
              Service ID (Train/Flight)
              <input
                value={serviceId}
                onChange={(e) => setServiceId(e.target.value)}
                placeholder="e.g. 12419 or LH903"
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 font-mono text-xs"
              />
            </label>
            <label className="text-xs">
              Station / Airport Code
              <input
                value={stationCode}
                onChange={(e) => setStationCode(e.target.value)}
                placeholder="e.g. CNB or FRA"
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 font-mono text-xs"
              />
            </label>
            <label className="text-xs">
              Platform / Gate
              <input
                value={platform}
                onChange={(e) => setPlatform(e.target.value)}
                placeholder="e.g. PF 9 or Gate B48"
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 font-mono text-xs"
              />
            </label>
            <label className="text-xs">
              Delay (Minutes)
              <input
                type="number"
                value={delayMin}
                onChange={(e) => setDelayMin(e.target.value)}
                placeholder="e.g. 35"
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 font-mono text-xs"
              />
            </label>
            <label className="text-xs sm:col-span-2">
              Status
              <select
                value={statusVal}
                onChange={(e) => setStatusVal(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs"
              >
                <option value="DELAYED">DELAYED</option>
                <option value="ON_TIME">ON_TIME</option>
                <option value="CANCELLED">CANCELLED</option>
              </select>
            </label>
          </div>

          <button
            disabled={!serviceId || submitting}
            onClick={handleConfirmObservation}
            className="mt-5 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-glacier px-4 py-3 text-xs font-bold text-navy hover:brightness-110 disabled:opacity-40"
          >
            <CheckCircle2 className="h-4 w-4" />
            {submitting ? "Confirming & Recalculating…" : "Confirm & Recalculate Active Journey"}
          </button>
        </SectionCard>
      </div>
    </div>
  );
}
