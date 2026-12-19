"use client";

import React, { useEffect, useState } from "react";
import { Share2, Trash2 } from "lucide-react";
import { api } from "@/lib/api";
import { useYatraStore } from "@/lib/store";
import { DataModeChip, SectionCard, StatusBadge } from "@/components/Badges";
import { PageIntro, Reveal } from "@/components/ui/Premium";

export default function TripsPage() {
  const { journeys, journey, setActiveJourneyId, lastSyncedAt, setToast } = useYatraStore();
  const [savedDests, setSavedDests] = useState<any[]>([]);
  const [profile, setProfile] = useState<any>(null);
  const [shareLink, setShareLink] = useState<any>(null);
  const [consent, setConsent] = useState(false);

  const loadAll = () => {
    api.savedDestinations().then((d) => setSavedDests(d.destinations || [])).catch(() => {});
    api.getProfile().then((d) => setProfile(d.profile)).catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const saveProfile = async () => {
    if (!profile) return;
    try {
      const res = await api.updateProfile(profile);
      setProfile(res.profile);
      setToast("Passenger preferences saved locally.", "success");
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  const createShare = async () => {
    if (!journey) return;
    try {
      const res = await api.createShareLink(journey.id, consent);
      setShareLink(res.share_link);
      setToast("Expiring read-only Journey Circle link created.", "success");
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  const revokeShare = async () => {
    if (!shareLink) return;
    try {
      await api.revokeShareLink(shareLink.token);
      setShareLink(null);
      setToast("Share link revoked.", "info");
    } catch (e: any) {
      setToast(e.message, "error");
    }
  };

  return (
    <div className="space-y-6">
      <Reveal>
        <PageIntro
          eyebrow="My trips"
          title="My Trips & Passenger Profile"
          description={
            <>
              Persisted locally in SQLite. Minimal personal data collected. Offline Shield snapshot cached at{" "}
              <span className="font-mono">{lastSyncedAt ? new Date(lastSyncedAt).toLocaleTimeString() : "not yet"}</span>.
            </>
          }
        />
      </Reveal>

      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard title="Active & Demo Journeys" subtitle="Click any journey to make it active">
          <div className="space-y-2.5">
            {journeys.map((j) => (
              <button
                key={j.id}
                onClick={() => {
                  setActiveJourneyId(j.id);
                  setToast(`Switched active journey to ${j.name}`, "info");
                }}
                className={`w-full rounded-xl border p-3.5 text-left transition ${
                  journey?.id === j.id
                    ? "border-glacier bg-glacier/10"
                    : "border-[var(--border)] bg-[var(--bg)] hover:border-electric/60"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold">{j.name}</span>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge status={j.status} />
                    <DataModeChip mode={j.data_mode} />
                  </div>
                </div>
                <p className="mt-1 text-[11px] text-slate-500 dark:text-mist/80">{j.description}</p>
              </button>
            ))}
          </div>
        </SectionCard>

        <SectionCard title="Passenger Preferences" subtitle="Used across Trip Architect & TransferIQ allowances">
          {profile ? (
            <div className="space-y-3 text-xs">
              <label className="block">
                Display Name
                <input
                  value={profile.display_name || ""}
                  onChange={(e) => setProfile({ ...profile, display_name: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2"
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label>
                  Preferred Language
                  <select
                    value={profile.preferred_language || "en"}
                    onChange={(e) => setProfile({ ...profile, preferred_language: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2"
                  >
                    <option value="en">English</option>
                    <option value="hi">Hindi</option>
                    <option value="hinglish">Hinglish</option>
                  </select>
                </label>
                <label>
                  Preferred Currency
                  <select
                    value={profile.preferred_currency || "INR"}
                    onChange={(e) => setProfile({ ...profile, preferred_currency: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2"
                  >
                    <option value="INR">INR</option>
                    <option value="USD">USD</option>
                    <option value="EUR">EUR</option>
                    <option value="CHF">CHF</option>
                  </select>
                </label>
              </div>
              <div className="grid grid-cols-2 gap-2 pt-1">
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={Boolean(profile.step_free_required)} onChange={(e) => setProfile({ ...profile, step_free_required: e.target.checked })} />
                  Step-free access
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={Boolean(profile.heavy_luggage)} onChange={(e) => setProfile({ ...profile, heavy_luggage: e.target.checked })} />
                  Heavy luggage
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={Boolean(profile.traveling_with_children)} onChange={(e) => setProfile({ ...profile, traveling_with_children: e.target.checked })} />
                  Family / children
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={Boolean(profile.limited_mobility)} onChange={(e) => setProfile({ ...profile, limited_mobility: e.target.checked })} />
                  Limited mobility
                </label>
              </div>
              <button onClick={saveProfile} className="rounded-xl bg-glacier px-4 py-2 font-bold text-navy hover:brightness-110">
                Save Preferences
              </button>
            </div>
          ) : (
            <p className="text-xs text-mist">Loading profile…</p>
          )}
        </SectionCard>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard title="Saved Destinations" subtitle="Bookmarked from Tourism Explorer">
          {savedDests.length === 0 ? (
            <p className="text-xs text-mist/80">No saved destinations yet. Bookmark places on the Tourism page.</p>
          ) : (
            <div className="space-y-2">
              {savedDests.map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                  <div>
                    <div className="font-bold">{d.name}</div>
                    <div className="text-[11px] text-mist">{d.country} · Best: {d.best_season}</div>
                  </div>
                  <button
                    onClick={async () => {
                      await api.removeSavedDestination(d.id);
                      loadAll();
                    }}
                    className="text-coralrisk hover:opacity-80"
                    aria-label="Remove saved destination"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </SectionCard>

        <SectionCard title="Journey Circle — Consent-Based Share Link" subtitle="Optional expiring read-only status token with instant revocation" right={<Share2 className="h-4 w-4 text-glacier" />}>
          {!shareLink ? (
            <div className="space-y-3 text-xs">
              <label className="flex items-start gap-2">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5" />
                <span>I explicitly consent to generating a 12-hour read-only status link for my active journey.</span>
              </label>
              <button
                disabled={!consent || !journey}
                onClick={createShare}
                className="rounded-xl bg-electric px-4 py-2 font-bold text-white disabled:opacity-40"
              >
                Generate Share Token
              </button>
            </div>
          ) : (
            <div className="space-y-3 text-xs">
              <div className="rounded-xl border border-glacier/40 bg-glacier/10 p-3 font-mono text-[11px] break-all">
                {typeof window !== "undefined" ? `${window.location.origin}/shared/${shareLink.token}` : `/shared/${shareLink.token}`}
                <div className="mt-1 text-mist">Expires: {shareLink.expires_at}</div>
              </div>
              <div className="flex flex-wrap gap-2">
                <a
                  href={`/shared/${shareLink.token}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-lg bg-glacier px-3 py-1.5 font-bold text-navy hover:brightness-110"
                >
                  Open Shared Page
                </a>
                <button
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(`${window.location.origin}/shared/${shareLink.token}`);
                      setToast("Share link copied.", "success");
                    } catch {
                      setToast("Copy failed — select the link text manually.", "warn");
                    }
                  }}
                  className="rounded-lg border border-[var(--border)] px-3 py-1.5 font-bold hover:bg-white/5"
                >
                  Copy Link
                </button>
                <button onClick={revokeShare} className="rounded-lg border border-coralrisk/50 bg-coralrisk/15 px-3 py-1.5 font-bold text-coralrisk">
                  Revoke Link Immediately
                </button>
              </div>
            </div>
          )}
        </SectionCard>
      </div>
    </div>
  );
}
