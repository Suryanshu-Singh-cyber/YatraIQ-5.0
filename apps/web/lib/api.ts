// Production deployments use a same-origin /api proxy (configured in next.config.mjs)
// so the browser never calls localhost. Local development keeps the direct backend URL.
export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  (process.env.NODE_ENV === "development" ? "http://127.0.0.1:5050" : "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || err.error || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}


export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ChatPayload {
  message: string;
  journey_id?: string;
  language: string;
  session_id?: string;
  history?: ChatTurn[];
}

export interface ChatStreamHandlers {
  onMeta?: (meta: any) => void;
  onToken?: (text: string) => void;
}

export const api = {
  health: () => request<{ status: string }>("/api/health"),
  systemStatus: () => request<Record<string, any>>("/api/system/status"),
  listJourneys: () => request<{ journeys: any[] }>("/api/journeys"),
  getJourney: (id: string, includeWeather = true) =>
    request<any>(`/api/journeys/${encodeURIComponent(id)}?include_weather=${includeWeather}`),
  addObservation: (id: string, body: Record<string, any>) =>
    request<any>(`/api/journeys/${encodeURIComponent(id)}/observations`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  injectConflictDemo: (id: string) =>
    request<any>(`/api/journeys/${encodeURIComponent(id)}/inject-conflict-demo`, {
      method: "POST",
    }),
  simulate: (id: string, body: Record<string, any>) =>
    request<any>(`/api/journeys/${encodeURIComponent(id)}/simulate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  approveRecovery: (id: string, body: Record<string, any>) =>
    request<any>(`/api/journeys/${encodeURIComponent(id)}/approve`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  stressTest: (id: string) =>
    request<any>(`/api/journeys/${encodeURIComponent(id)}/stress-test`),
  resetDemo: () => request<any>("/api/demo/reset", { method: "POST" }),
  ocrStatus: () => request<any>("/api/ocr/status"),
  ocrParseText: (rawText: string, journeyId?: string) => {
    const fd = new FormData();
    fd.append("raw_text", rawText);
    if (journeyId) fd.append("journey_id", journeyId);
    return request<any>("/api/ocr/parse-text", { method: "POST", body: fd });
  },
  ocrExtractImage: (file: File, journeyId?: string, fallbackText?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (journeyId) fd.append("journey_id", journeyId);
    if (fallbackText) fd.append("fallback_text", fallbackText);
    return request<any>("/api/ocr/extract", { method: "POST", body: fd });
  },
  destinations: (category?: string, q?: string) => {
    const p = new URLSearchParams();
    if (category && category !== "all") p.set("category", category);
    if (q) p.set("q", q);
    const qs = p.toString();
    return request<{ destinations: any[]; data_mode: string; notice: string }>(
      `/api/tourism/destinations${qs ? `?${qs}` : ""}`
    );
  },
  destinationDetail: (id: string) =>
    request<any>(`/api/tourism/destinations/${encodeURIComponent(id)}`),
  compareTrip: (origin: string, destination: string, opts?: { budget?: number; mode?: string; language?: string; travel_date?: string; passengers?: number }) => {
    const p = new URLSearchParams({ origin, destination });
    if (opts?.budget) p.set("budget", String(opts.budget));
    if (opts?.mode) p.set("mode", opts.mode);
    if (opts?.language) p.set("language", opts.language);
    if (opts?.travel_date) p.set("travel_date", opts.travel_date);
    if (opts?.passengers) p.set("passengers", String(opts.passengers));
    return request<{
      plan: any;
      reply: string;
      quick_replies: string[];
      stage: string;
      data_mode: string;
      notice: string;
    }>(`/api/trip/compare?${p.toString()}`);
  },
  generateItinerary: (body: Record<string, any>) =>
    request<any>("/api/itineraries/generate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listItineraries: () => request<{ itineraries: any[] }>("/api/itineraries"),
  deleteItinerary: (id: string) =>
    request<any>(`/api/itineraries/${encodeURIComponent(id)}`, { method: "DELETE" }),
  savedDestinations: () => request<{ destinations: any[] }>("/api/saved-destinations"),
  saveDestination: (id: string) =>
    request<any>(`/api/saved-destinations/${encodeURIComponent(id)}`, { method: "POST" }),
  removeSavedDestination: (id: string) =>
    request<any>(`/api/saved-destinations/${encodeURIComponent(id)}`, { method: "DELETE" }),
  aiStatus: () => request<any>("/api/ai/status"),
  chat: (body: ChatPayload) =>
    request<any>("/api/ai/chat", { method: "POST", body: JSON.stringify(body) }),
  chatStream: async (body: ChatPayload, handlers: ChatStreamHandlers, signal?: AbortSignal) => {
    const res = await fetch(`${API_BASE}/api/ai/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
      signal,
    });
    if (!res.ok || !res.body) {
      let detail = `Request failed (${res.status})`;
      try {
        const err = await res.json();
        detail = err.detail || err.error || detail;
      } catch {
        // ignore parse error
      }
      throw new Error(detail);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx = buffer.indexOf("\n\n");
      while (idx !== -1) {
        const raw = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        let event = "message";
        let data = "";
        for (const line of raw.split("\n")) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          else if (line.startsWith("data:")) data += line.slice(5).trim();
        }
        if (data) {
          try {
            const parsed = JSON.parse(data);
            if (event === "meta") handlers.onMeta?.(parsed);
            else if (event === "token") handlers.onToken?.(parsed.text || "");
          } catch {
            // ignore malformed chunk
          }
        }
        idx = buffer.indexOf("\n\n");
      }
    }
  },
  voiceSTT: (file: Blob, languageCode: string) => {
    const fd = new FormData();
    fd.append("file", file, "recording.wav");
    fd.append("language_code", languageCode);
    return request<{ transcript: string; language_code?: string | null; model: string; engine: string }>(
      "/api/voice/stt",
      { method: "POST", body: fd }
    );
  },
  voiceTTS: (body: { text: string; language: string; speaker?: string }) =>
    request<{ audio_base64: string; mime: string; language_code: string; model: string }>("/api/voice/tts", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getProfile: () => request<{ profile: any }>("/api/profile"),
  updateProfile: (body: Record<string, any>) =>
    request<{ profile: any }>("/api/profile", { method: "PUT", body: JSON.stringify(body) }),
  allAlerts: () => request<{ alerts: any[] }>("/api/alerts"),
  runBenchmark: () => request<any>("/api/benchmark/run", { method: "POST" }),
  createShareLink: (journeyId: string, consentConfirmed: boolean) =>
    request<any>("/api/share-links", {
      method: "POST",
      body: JSON.stringify({ journey_id: journeyId, expires_hours: 12, consent_confirmed: consentConfirmed }),
    }),
  revokeShareLink: (token: string) =>
    request<any>(`/api/share-links/${encodeURIComponent(token)}`, { method: "DELETE" }),
  getShareLink: (token: string) =>
    request<any>(`/api/share-links/${encodeURIComponent(token)}`),
  watchJourney: (id: string) =>
    request<any>(`/api/journeys/${encodeURIComponent(id)}/watch`, { method: "POST" }),
};

export function formatLocalTime(iso?: string | null): string {
  if (!iso) return "—";
  // Preserve source timezone offset cleanly from ISO string HH:MM
  const match = iso.match(/T(\d{2}:\d{2})/);
  const tzMatch = iso.match(/([+-]\d{2}:\d{2}|Z)$/);
  if (match) {
    const tz = tzMatch
      ? tzMatch[1] === "+05:30"
        ? "IST"
        : tzMatch[1] === "+01:00"
          ? "CET"
          : tzMatch[1] === "+00:00" || tzMatch[1] === "Z"
            ? "UTC"
            : tzMatch[1]
      : "";
    return `${match[1]}${tz ? ` ${tz}` : ""}`;
  }
  return iso;
}
