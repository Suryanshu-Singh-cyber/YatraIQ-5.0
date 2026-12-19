"use client";

import { create } from "zustand";
import { api } from "./api";
import type { Assessment, Journey } from "./types";

interface YatraState {
  activeJourneyId: string;
  journeys: Journey[];
  journey: Journey | null;
  assessment: Assessment | null;
  history: any[];
  alerts: any[];
  approvals: any[];
  loading: boolean;
  error: string | null;
  offlineCached: boolean;
  isOffline: boolean;
  lastSyncedAt: string | null;
  toast: { message: string; type: "info" | "success" | "warn" | "error" } | null;

  setToast: (msg: string | null, type?: "info" | "success" | "warn" | "error") => void;
  setActiveJourneyId: (id: string) => Promise<void>;
  loadJourneys: () => Promise<void>;
  refreshActive: () => Promise<void>;
  resetDemo: () => Promise<void>;
}

const CACHE_KEY = "yatraiq_offline_shield_v5";

export const useYatraStore = create<YatraState>((set, get) => ({
  activeJourneyId: "demo-in-winter-rail",
  journeys: [],
  journey: null,
  assessment: null,
  history: [],
  alerts: [],
  approvals: [],
  loading: false,
  error: null,
  offlineCached: false,
  isOffline: false,
  lastSyncedAt: null,
  toast: null,

  setToast: (message, type = "info") => {
    set({ toast: message ? { message, type } : null });
    if (message) {
      setTimeout(() => {
        if (get().toast?.message === message) set({ toast: null });
      }, 4200);
    }
  },

  setActiveJourneyId: async (id) => {
    set({ activeJourneyId: id });
    await get().refreshActive();
  },

  loadJourneys: async () => {
    try {
      const data = await api.listJourneys();
      set({ journeys: data.journeys || [] });
      if (!get().journey) {
        const exists = (data.journeys || []).some((j: Journey) => j.id === get().activeJourneyId);
        const target = exists ? get().activeJourneyId : data.journeys?.[0]?.id;
        if (target) {
          set({ activeJourneyId: target });
          await get().refreshActive();
        }
      }
    } catch (e: any) {
      // Load offline snapshot if available
      if (typeof window !== "undefined") {
        const raw = localStorage.getItem(CACHE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw);
          set({
            journey: parsed.journey,
            assessment: parsed.assessment,
            lastSyncedAt: parsed.savedAt,
            offlineCached: true,
            error: "Offline Shield active — showing last cached snapshot.",
          });
          return;
        }
      }
      set({ error: e.message || "Unable to connect to YatraIQ backend API." });
    }
  },

  refreshActive: async () => {
    const id = get().activeJourneyId;
    if (!id) return;
    set({ loading: true, error: null });
    try {
      const data = await api.getJourney(id, true);
      const savedAt = new Date().toISOString();
      set({
        journey: data.journey,
        assessment: data.assessment,
        history: data.history || [],
        alerts: data.alerts || [],
        approvals: data.approvals || [],
        loading: false,
        offlineCached: false,
        lastSyncedAt: savedAt,
      });
      if (typeof window !== "undefined") {
        localStorage.setItem(
          CACHE_KEY,
          JSON.stringify({ journey: data.journey, assessment: data.assessment, savedAt })
        );
      }
    } catch (e: any) {
      // Offline Shield: fall back to the last confirmed snapshot with its timestamp.
      if (typeof window !== "undefined") {
        try {
          const raw = localStorage.getItem(CACHE_KEY);
          if (raw) {
            const parsed = JSON.parse(raw);
            set({
              journey: parsed.journey,
              assessment: parsed.assessment,
              lastSyncedAt: parsed.savedAt,
              offlineCached: true,
              isOffline: true,
              loading: false,
              error: "OFFLINE / CACHED — showing last confirmed snapshot. Live verification is unavailable.",
            });
            return;
          }
        } catch { /* ignore corrupt cache */ }
      }
      set({ loading: false, isOffline: true, error: e.message || "Failed to load journey." });
    }
  },

  resetDemo: async () => {
    set({ loading: true });
    try {
      await api.resetDemo();
      await get().loadJourneys();
      set({ activeJourneyId: "demo-in-winter-rail" });
      await get().refreshActive();
      get().setToast("Demo journeys reset to clean baseline.", "success");
    } catch (e: any) {
      set({ loading: false });
      get().setToast(e.message || "Demo reset failed", "error");
    }
  },
}));
