# YatraIQ 5.1

**Every journey. Every connection. One intelligent travel companion.**

YatraIQ 5.1 is a winter travel rescue and trip-planning platform. It answers one question when fog, snow, or delays hit:

> "What should I do now, how certain is that recommendation, and what will I lose if I wait?"

Built for **AWS Winter Hacks 2026**.

## What is working

- **Winter rail recovery demo** — deterministic synthetic journey from Lucknow to Delhi via Kanpur with a tight connection at risk from winter fog.
- **Uncertainty-aware connection assessment** — best/worst slack bounds, conflicting-source detection, transfer-time bounds, and a clear `UNCERTAIN` / `LIKELY_FEASIBLE` / `LIKELY_MISSED` state.
- **OptionDecay and WaitWise** — shows how many recovery options remain if you wait, when the first cost jump happens, and when to wait or switch.
- **AnnouncementLens OCR** — real Tesseract OCR on the server when available; on hosted runtimes without Tesseract, the app runs genuine in-browser OCR with `tesseract.js`, then extracts structured fields, requires passenger confirmation, and recalculates the journey (no preloaded answer).
- **YatraSaathi assistant** — Sarvam AI chat, speech-to-text (`saaras:v4`), and text-to-speech (`bulbul:v3`) with Hindi, English, and Hinglish support. When Sarvam is absent and Ollama runs locally, the real **Strands Agents SDK** (`strands-agents` 1.x + `OllamaModel`) executes bounded read-only engine tools (max 4 calls, 75 s timeout). Deterministic grounded fallback always works.
- **Regret Analysis** — compares Switch now / Wait 15 min / Wait 30 min / Continue original using engine outputs, with a waiting curve chart.
- **Change Watch** — compares each evaluation with the previous stored assessment and reports what changed, why it matters, what to verify, and the estimated decision time; alerts are deduplicated with cooldown keys.
- **Journey Circle** — read-only `/shared/[token]` page with status, arrival range, last update, passenger-approved update, expiry and revocation.
- **Offline Journey Shield** — service worker caches the app shell; the last confirmed snapshot is shown as OFFLINE/CACHED with its saved time; live actions are disabled offline; reconnect retries sync.
- **RescueKit** — constraint-aware passenger assistance with official links (RailMadad, IRCTC / helpline 139) and clear disclaimers.
- **JourneyGraph ripple visualization** — draws real nodes and edges (legs, recovery option, commitments) returned by the engine.
- **Guided judge demo** — `/demo` 12-step walkthrough with reproducible reset that only affects synthetic demo journeys.
- **Voice controls** — microphone on the assistant page, global floating microphone button, automatic language detection from STT, and male/female Sarvam voice options.
- **Trip comparison** — train, flight, bus, and car estimates with live Open-Meteo weather. Date and travellers now change the displayed result and total fare estimate.
- **Recovery and DecisionTwin** — conditional recovery candidates, what-if simulation, stale-revision approval guard, and resilience stress test.
- **AWS SAM integration** — Python 3.13 Lambda functions for health, risk assessment (`POST /assess`), observation processing, and scheduled monitoring. Local invocation, local API, DynamoDB Local round-trip, and FastAPI parity are verified; see `docs/evidence/sam-evidence.json`.
- **Reproducible benchmark** — 14 synthetic scenarios compare a point-ETA baseline with YatraIQ 5.1 (`benchmark_results.json`); synthetic results, not real-world accuracy.

## Architecture

```text
Next.js 15 (apps/web) ──HTTPS──▶ FastAPI (backend/main.py) ──▶ Canonical Decision Engine
                                              │                  backend/domain/engine.py
                                              ├──▶ Sarvam AI (chat / STT / TTS)
                                              ├──▶ Open-Meteo (live weather)
                                              ├──▶ Tesseract OCR + field parser
                                              └──▶ SQLite (local state)

AWS SAM (template.yaml)
  API Gateway ──▶ Lambda python3.13: /health, /assess, /observations
  EventBridge Scheduler ──▶ Lambda monitor_handler ──▶ canonical engine
  DynamoDB + SNS + CloudWatch Logs configured for cloud deployment
```

All consumers use the same decision engine. There is no duplicate decision logic.

## Verified commands and results

Run from the project root.

```bash
# Optional local agent SDK (needed on Render and for local Strands execution)
pip install -r requirements.txt -r requirements-agent.txt

# Backend tests — 53 passed at time of writing
python -m pytest -q tests/test_decision_engine.py

# Playwright E2E — 8 passed (needs local backend 5050 and production frontend build on 3005)
# E2E_BASE_URL=http://127.0.0.1:3005 python -m pytest tests/e2e -q

# Frontend typecheck and production build
cd apps/web
npm run typecheck
npm run build

# Full local AWS verification (validate, build, invoke, start-api, DynamoDB Local, comparison)
python scripts/verify_aws_local.py --skip-build
```

### AWS SAM local verification

```bash
sam validate --lint --template-file template.yaml
sam build --template-file template.yaml
sam local invoke YatraIQHealthFunction
sam local invoke YatraIQRiskFunction --event events/risk.json --env-vars events/local-env.json
sam local invoke YatraIQMonitorFunction --event events/monitor.json --env-vars events/local-env.json
sam local start-api --env-vars events/local-env.json --port 3001
# GET  http://127.0.0.1:3001/health  -> 200
# POST http://127.0.0.1:3001/assess  -> 200, engine canonical-v5
```

Real local invocation output is saved in `docs/evidence/sam-local.log` and structured proof in `docs/evidence/sam-evidence.json`.

- These results are **local SAM execution**, not an AWS cloud deployment.
- No AWS account credentials were available. No paid AWS resources were created.
- `AWS_MODE=false` is used for local SAM runs. DynamoDB Local is exercised in a separate local Docker container; SNS stays `SKIPPED_LOCAL_MODE`.
- Cloud deployment uses `sam deploy --guided` after AWS credentials and budget approval.

### OCR verification

Requirements: Tesseract binary and `TESSERACT_CMD` in `.env` or on `PATH`.

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 5050
curl -s http://127.0.0.1:5050/api/ocr/status
curl -s -X POST -F "file=@fixtures/sample_train_announcement.png" \
  -F "journey_id=demo-in-winter-rail" http://127.0.0.1:5050/api/ocr/extract
```

Verified result: `ocr_used=true`; extracted train `12419`, station `CNB`, platform `PF 9`, delay `35` minutes, ETA `07:50`, date `2026-01-15`. The flight sample extracts `LH903`, `Gate B48`, delay `45` minutes.

### Voice verification

Sarvam STT, chat, and TTS were tested live with a configured key. Hosted verification on 2026-12-19 (`docs/evidence/live-sarvam.log`): chat used `SARVAM:sarvam-105b-conversations` with four grounded engine tools and a Hinglish reply using real slack bounds and the 07:22–07:38 arrival range; TTS used `SARVAM:bulbul:v3` with female speaker `shreya` and returned 274,758 bytes of audio in 4.39 s. Keys stay on the backend and are never sent to the browser.

### Production smoke and evidence files

- `docs/evidence/production-smoke.log` — live browser run: hosted OCR from an empty textarea in 8.8 s, filled fields, confirmation gate (rev 2→3), ripple graph, RescueKit, Sarvam evidence panel, share link.
- `docs/evidence/strands-agent.log` — real Strands Agents SDK tool execution locally.
- `docs/evidence/dynamodb-local.json` — DynamoDB Local persist + read-back.
- `benchmark_results.json`, `test_results.json` — regenerated benchmark and test summary.
- `docs/FINAL_WINNING_READINESS_REPORT.md` — complete readiness report with advisory scores and manual actions.

## Setup

### Windows quick start

```bat
SETUP.bat
START.bat
```

`START.bat` starts the backend, waits for `/api/health`, starts the frontend, waits for port 3005, and opens the browser.

For the prepared demo baseline, run `START_DEMO.bat` instead. It also resets demo journeys.

### Manual start

```bash
# Terminal 1 — backend (http://127.0.0.1:5050)
python -m uvicorn backend.main:app --host 127.0.0.1 --port 5050

# Terminal 2 — frontend (http://localhost:3005)
cd apps/web
npm run dev
```

### Environment variables

Copy `.env.example` to `.env`. Important values:

- `SARVAM_API_KEY` — optional; without it the assistant uses the deterministic fallback.
- `TESSERACT_CMD` — path to `tesseract.exe` for image OCR.
- `PUBLIC_DEMO_MODE=true` — restrict mutations to `demo-*` journeys and rate-limit AI/voice calls.
- `CORS_ORIGINS` — comma-separated allowed browser origins.
- `DATABASE_PATH` — SQLite file path (`/tmp/yatraiq.db` on ephemeral free hosts).

## Public deployment

The repository includes `render.yaml` for the FastAPI backend and `apps/web/vercel.json` for the Next.js frontend. The frontend calls same-origin `/api/*`; Next.js rewrites those calls to the server-side `BACKEND_URL`. The browser never calls `localhost` in production.

Live backend: `https://yatraiq-5-0.onrender.com` (`GET /api/health` returns 200).
Live frontend: `https://yatra-iq-5-0-7i6p-dusky.vercel.app` (home 200, `/api/health` 200).

Required deployment settings:

- Backend: `SARVAM_API_KEY` (server-side only), `PUBLIC_DEMO_MODE=true`, `DATABASE_PATH=/tmp/yatraiq.db`, `ENABLE_OLLAMA=false`, `ENABLE_BEDROCK=false`, `AWS_MODE=false`, `CORS_ORIGINS=<frontend URL>`.
- Frontend: `BACKEND_URL=https://yatraiq-5-0.onrender.com`.

Vercel dashboard settings (browser deploy):

- Root Directory: `apps/web`
- Framework Preset: `Next.js`
- Install Command: `npm install`
- Build Command: `npm run build`
- Output Directory: `.next` (default)
- Environment variable: `BACKEND_URL=https://yatraiq-5-0.onrender.com` for Production
- Do not set a Root Directory prefix in commands. `apps/web/vercel.json` has no path prefix.

Free-host limitations:

- The database is temporary. Data can reset on restart or redeploy.
- Free services sleep after inactivity, so the first request can be slow (cold start).
- AI and voice endpoints are limited per IP in public demo mode.
- The public app uses synthetic demo journeys and does not accept real personal journey data.

Deployment is not complete until actual public URLs are verified from a separate browser session.

## AWS integration details

- `template.yaml` uses runtime `python3.13`, matching local Python and available Lambda container images.
- `backend/handlers/aws_lambda.py` exposes `health_handler`, `risk_handler`, `monitor_handler`, and `observation_handler`.
- `risk_handler` is connected to `POST /assess` and returns connection bounds, WaitWise, SignalTrust, OptionDecay, and feasible recovery count from the canonical engine.
- Local mode truthfully shows `SKIPPED_LOCAL_MODE` for DynamoDB and SNS.
- Cloud resources are defined but not deployed.

## Data transparency

- `LIVE` — real Open-Meteo weather response.
- `SIMULATED` — synthetic demo transport schedules and injected observations.
- `PASSENGER_OBSERVED` — user-confirmed OCR or manual capture.
- `ESTIMATED` — fares, durations, and tourism budget splits.

## Limitations

- Fares, schedules, and tourism costs are estimates or synthetic demo data, not live carrier inventory.
- The app does not book, cancel, or pay for tickets.
- CrowdSignal is deferred and not implemented; no crowd data is claimed.
- Cloud AWS deployment (DynamoDB, SNS, EventBridge) is configured but not deployed; local SAM and local DynamoDB are verified.
- Server-side Tesseract is English-trained in this environment; in-browser OCR requests English + Hindi traineddata but Hindi OCR quality is not guaranteed.
- Hosted Render uses ephemeral `/tmp` SQLite storage; data can reset on redeploy.
- Hosted Render has no Ollama model, so Strands is active only on local/Ollama runtimes; hosted assistant uses Sarvam AI when `SARVAM_API_KEY` is set, otherwise deterministic fallback.
- Explicit passenger constraints come from the stored profile; a full profile-to-journey sync UI is limited.
- Benchmark scenarios are synthetic and self-authored; they do not prove real-world accuracy.

## Repository docs

- [Architecture](docs/ARCHITECTURE.md)
- [Features](docs/FEATURES.md)
- [AWS status](docs/AWS_STATUS.md)
- [Security](docs/SECURITY.md)
- [Demo script](docs/DEMO_SCRIPT.md)
- [Submission write-up](docs/SUBMISSION.md)
- [2m45s video script](docs/DEMO_VIDEO_SCRIPT.md)
- [Submission checklist](docs/SUBMISSION_CHECKLIST.md)
- [Limitations](docs/LIMITATIONS.md)
- [Implementation audit](docs/FINAL_IMPLEMENTATION_AUDIT.md)

## AI-tool disclosure

This project was built with help from the following AI tools: **Devin, ChatGPT, Antigravity, and FreeBuff**. All generated code was reviewed, tested, and adapted by the team. AI outputs are not presented as real user data, real bookings, or verified cloud deployments.

## License

MIT License. See [LICENSE](LICENSE). Third-party attribution is included in the license file.
