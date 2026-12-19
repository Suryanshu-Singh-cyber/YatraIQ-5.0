# YatraIQ 5.0

**Every journey. Every connection. One intelligent travel companion.**

YatraIQ 5.0 is a winter travel recovery and trip-planning platform. It answers one question when fog, snow, or delays hit:

> "What should I do now, how certain is that recommendation, and what will I lose if I wait?"

Built for **AWS Winter Hacks 2026**.

## What is working

- **Winter rail recovery demo** — deterministic synthetic journey from Lucknow to Delhi via Kanpur with a tight connection at risk from winter fog.
- **Uncertainty-aware connection assessment** — best/worst slack bounds, conflicting-source detection, transfer-time bounds, and a clear `UNCERTAIN` / `LIKELY_FEASIBLE` / `LIKELY_MISSED` state.
- **OptionDecay and WaitWise** — shows how many recovery options remain if you wait, when the first cost jump happens, and when to wait or switch.
- **AnnouncementLens OCR** — real Tesseract OCR on announcement images, structured field extraction, user confirmation gate, and journey recalculation.
- **YatraSaathi assistant** — Sarvam AI chat, speech-to-text (`saaras:v4`), and text-to-speech (`bulbul:v3`) with Hindi, English, and Hinglish support. Deterministic grounded fallback works without an API key.
- **Voice controls** — microphone on the assistant page, global floating microphone button, automatic language detection from STT, and male/female Sarvam voice options.
- **Trip comparison** — train, flight, bus, and car estimates with live Open-Meteo weather. Date and travellers now change the displayed result and total fare estimate.
- **Recovery and DecisionTwin** — conditional recovery candidates, what-if simulation, stale-revision approval guard, and resilience stress test.
- **AWS SAM integration** — Python 3.13 Lambda functions for health, risk assessment (`POST /assess`), observation processing, and scheduled monitoring. Local invocation and local API work; see `docs/evidence/sam-local.log`.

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
# Backend tests — 40 passed at time of writing (37 original + 3 regression tests)
python -m pytest -q

# Frontend typecheck and production build
cd apps/web
npm run typecheck
npm run build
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

Real local invocation output is saved in `docs/evidence/sam-local.log`.

- These results are **local SAM execution**, not an AWS cloud deployment.
- No AWS account credentials were available. No paid AWS resources were created.
- `AWS_MODE=false` is used for local runs. DynamoDB and SNS return `SKIPPED_LOCAL_MODE`.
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

Sarvam STT, chat, and TTS were tested live with a configured key. Female voice `shreya` returned a WAV file with model `bulbul:v3`. Keys stay on the backend and are never sent to the browser.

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
- CrowdSignal, Change Watch, and Regret Analysis are not implemented.
- Recipient-only Journey Circle page is not implemented.
- Cloud AWS deployment (DynamoDB, SNS, EventBridge) is configured but not deployed.
- Tesseract OCR is English-trained in this environment. Hindi image OCR is not verified.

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
