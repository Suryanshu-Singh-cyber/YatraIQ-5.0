"use client";

import React, { useEffect, useState } from "react";
import { api, formatLocalTime } from "@/lib/api";
import { SectionCard, StatusBadge } from "@/components/Badges";
import { PageIntro, Reveal } from "@/components/ui/Premium";

export default function SharedJourneyPage({ params }: { params: Promise<{ token: string }> }) {
  const [token, setToken] = useState<string>("");
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    params.then((p) => setToken(p.token));
  }, [params]);

  useEffect(() => {
    if (!token) return;
    setLoading(true);
    api
      .getShareLink(token)
      .then(setData)
      .catch((e: any) => setError(e.message || "Share link is invalid, expired, or revoked."))
      .finally(() => setLoading(false));
  }, [token]);

  if (loading) {
    return <div className="h-48 animate-pulse rounded-2xl bg-[var(--surface)]" />;
  }

  if (error || !data) {
    return (
      <div className="mx-auto max-w-2xl">
        <SectionCard title="Journey Circle link unavailable">
          <p className="text-sm text-coralrisk">{error || "Share link is invalid, expired, or revoked."}</p>
          <p className="mt-2 text-xs text-mist">Ask the passenger for a new read-only link.</p>
        </SectionCard>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <Reveal>
        <PageIntro
          eyebrow="Journey Circle — read-only"
          title={data.journey_name}
          description="Passenger-approved summary. This page is read-only and contains no personal or account data."
          right={<StatusBadge status={data.status} />}
        />
      </Reveal>

      <SectionCard title="Journey status" subtitle={data.narrative}>
        <p className="text-sm font-bold">{data.headline}</p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
            <div className="text-[10px] uppercase tracking-wider text-mist">Estimated arrival range</div>
            <div className="mt-1 font-mono font-semibold">
              {formatLocalTime(data.estimated_arrival_range?.earliest)} → {formatLocalTime(data.estimated_arrival_range?.latest)}
            </div>
          </div>
          <div className="rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
            <div className="text-[10px] uppercase tracking-wider text-mist">Recovery plan</div>
            <div className="mt-1 font-semibold">
              {data.recovery_plan_selected ? data.approved_plan_title || "Passenger selected a recovery plan." : "Not selected yet."}
            </div>
          </div>
        </div>
        <p className="mt-3 text-[11px] text-mist">
          Last updated: {new Date(data.updated_at).toLocaleString()} · Link expires: {new Date(data.expires_at).toLocaleString()} · Data: {data.data_mode}
        </p>
        <p className="mt-1 text-[11px] text-amberwarn">
          Status may change. This is decision support, not a guarantee that a connection will be made.
        </p>
      </SectionCard>

      {data.family_update_draft && (
        <SectionCard title="Passenger update" subtitle="Draft approved for sharing by the passenger">
          <p className="rounded-xl border border-glacier/40 bg-glacier/10 p-3 text-xs">{data.family_update_draft}</p>
        </SectionCard>
      )}
    </div>
  );
}
