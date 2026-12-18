# YatraIQ 5.0
**Every journey. Every connection. One intelligent travel companion.**

*Global Agentic Travel Intelligence, Tourism and Journey Recovery Platform — AWS Winter Hacks 2026*

## Why YatraIQ?
Traditional booking apps help you find a ticket. **YatraIQ 5.0** answers the question that matters when winter fog, snow, or delays strike:

> *"What should I do now, how certain is that recommendation, and what will I lose if I wait?"*

## Architecture
- **Canonical Decision Engine (`backend/domain/engine.py`)** — single source of truth shared by FastAPI, AWS Lambda handlers, DecisionTwin simulations, YatraSaathi AI tools, and the real benchmark runner.
- **Backend (`backend/`)** — Python FastAPI, Pydantic v2, SQLite (local persistence), HTTPX (real Open-Meteo weather), Pillow + pytesseract (AnnouncementLens 2.0 OCR with typed fallback), and Ollama agentic tool orchestrator with deterministic multilingual fallback (English, Hindi, Hinglish).
- **Frontend (`apps/web/`)** — Next.js App Router, TypeScript, Tailwind CSS, Framer Motion, Recharts, Zustand. Supports dark & light themes and responsive desktop/tablet/mobile layouts.
- **AWS Infrastructure (`template.yaml`)** — AWS SAM template for Lambda, EventBridge Scheduler, DynamoDB, SNS material alerts, and CloudWatch structured logs.

## Quick Start (Windows)
```bat
SETUP.bat
START_DEMO.bat
```
Or manually in two terminals:
```bash
# Terminal 1 — Backend API (http://127.0.0.1:5050)
python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 5050

# Terminal 2 — Frontend (http://localhost:3005)
cd apps/web
npm run dev
```

## Testing & Benchmark
```bash
python scripts/run_tests.py
```
Outputs real executed `test_results.json` and `benchmark_results.json` displayed live inside the **Intelligence Lab** (`/lab`).

## AWS Deployment Guide (Optional — Requires Authorized Credentials)
Do **not** deploy billable resources without reviewing AWS pricing and setting up a budget alarm.
```bash
sam validate --template-file template.yaml
sam build --template-file template.yaml
sam deploy --guided
```
Cleanup: `sam delete --stack-name <your-stack-name>`

## Data Mode Transparency
Every screen clearly tags data provenance:
- `LIVE` — real Open-Meteo weather response
- `CACHED` — cached weather snapshot
- `PASSENGER_OBSERVED` / `USER_ENTERED` — confirmed Smart Capture / manual input
- `SIMULATED` — deterministic synthetic transport schedules for demo journeys
- `ESTIMATED` — curated tourism suggestions and budget splits

## Documentation
- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [FEATURES.md](docs/FEATURES.md)
- [AWS_STATUS.md](docs/AWS_STATUS.md)
- [SECURITY.md](docs/SECURITY.md)
- [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)
- [SUBMISSION.md](docs/SUBMISSION.md)
- [LIMITATIONS.md](docs/LIMITATIONS.md)
