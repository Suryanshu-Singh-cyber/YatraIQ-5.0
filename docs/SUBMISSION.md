# YatraIQ 5.0 — Submission Write-Up

## One-line pitch

YatraIQ 5.0 tells a winter traveller what to do now, how certain that advice is, and what they lose if they wait.

## Problem

Winter fog and snow cause delays, platform changes, and missed connections. Existing travel apps show a ticket or a single ETA. They do not show uncertainty, option decay, or a safe recovery plan.

## Solution

YatraIQ 5.0 combines:

1. **Truthful risk assessment** — bounds instead of a fake single ETA.
2. **OptionDecay** — remaining recovery options and cost jumps if the traveller waits.
3. **Recovery planning** — conditional alternatives with last-safe-switch timing.
4. **AnnouncementLens OCR** — reads an announcement board image with real Tesseract OCR, extracts fields, asks for confirmation, then recalculates the journey.
5. **YatraSaathi voice assistant** — Sarvam AI chat, STT, and TTS in English, Hindi, and Hinglish, with deterministic fallback.
6. **Genuine AWS integration** — AWS SAM template and Python 3.13 Lambda handlers sharing the same canonical decision engine. Local Lambda invoke and local API are verified; logs are in `docs/evidence/sam-local.log`.

## Winter railway scenario

Train 12419 (Gomti Express) arrives at Kanpur Central late because of dense winter fog. The traveller has a connecting train to Delhi. Two sources disagree on arrival time, so the engine reports `UNCERTAIN` with worst slack `-20` minutes and best slack `+8` minutes. It advises `WAIT_AND_RECHECK` and shows the cost jump if the traveller waits 60 minutes.

## Architecture

- Next.js 15 frontend with 10 routes and a global microphone button.
- FastAPI backend with SQLite, Open-Meteo weather, Tesseract OCR, and Sarvam AI.
- One canonical deterministic decision engine used by the API, assistant tools, benchmark, and Lambda handlers.
- AWS SAM: API Gateway, Lambda (Python 3.13), EventBridge Scheduler, DynamoDB, SNS, CloudWatch Logs.

## Verified evidence

- Backend: `40 passed` (pytest).
- Frontend: `npm run typecheck` passed; `npm run build` passed with 13 static routes.
- SAM: `sam build` passed; `sam local invoke` passed for health, risk, and monitor; `sam local start-api` returned HTTP 200 for `GET /health` and `POST /assess` on runtime `python3.13`.
- OCR: real Tesseract OCR extracted train 12419, CNB, PF 9, delay 35 minutes, ETA 07:50, date 2026-01-15; flight sample extracted LH903, Gate B48, delay 45 minutes.
- Voice: Sarvam chat used `sarvam-105b-conversations`; TTS used `bulbul:v3`; female speaker `shreya` returned WAV audio.
- Workflow: OCR-confirmed observation increased journey revision and recalculated the assessment; stress test returned `STRONG` (6 cases, 0 fragile).

## Honest limitations

- AWS cloud deployment was not done because AWS credentials were unavailable. Local AWS SAM execution is real and logged.
- Public GitHub repository: `https://github.com/Suryanshu-Singh-cyber/YatraIQ-5.0`.
- Live backend: `https://yatraiq-5-0.onrender.com` (verified `GET /api/health` -> 200).
- Live frontend: `https://yatra-iq-5-0-7i6p-dusky.vercel.app` (verified home, `/api/health`, and `/api/ocr/status`).
- Free hosting limitations: temporary database, cold starts, and rate limits.
- Fares and demo schedules are estimates or synthetic data.
- CrowdSignal, Change Watch, and Regret Analysis are not implemented.
- Public free hosting has temporary storage and cold starts.

## AI-tool disclosure

Built with help from Devin, ChatGPT, Antigravity, and FreeBuff. All output was tested and adapted by the team.
