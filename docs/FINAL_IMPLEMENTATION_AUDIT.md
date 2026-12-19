# YatraIQ 5.0 — Final Implementation Audit

- **Audit date:** 2026-12-19
- **Project path audited:** `C:\Projects\YatraIQ_5.0`
- **Audit type:** Read-only, evidence-based. No source code was changed.
- **Auditor roles:** Senior software architect, QA engineer, AWS specialist, competitive hackathon evaluator.
- **Method:** File inspection, live HTTP calls to the running backend (`127.0.0.1:5050`) and frontend (`localhost:3005`), pytest run, TypeScript typecheck, Next.js production build, SAM validation/build attempts, direct Lambda handler invocation, and SQLite persistence test. Earlier-session browser evidence is marked as such and was not re-run in this session.

> Evidence labels used in this report:
> - **VERIFIED WORKING** — code exists, a test or live call executed and returned the expected result in this audit or a directly documented prior session check.
> - **PARTIAL** — some real behavior works, but a required part is missing, simulated, or not reachable end-to-end.
> - **MISSING** — no implementation found.
> - **IMPLEMENTED BUT UNTESTED** — code exists but no executed evidence was found.
> - **SIMULATED** — result comes from synthetic fixture data by design.

---

## 0. What Was Done So Far (Project History)

Git history on `main` has **3 commits, all dated 2026-12-19**:

1. `a982474` — Standardize YatraIQ 5.0 on backend port 5050 and frontend port 3005.
2. `42e2a56` — Add Sarvam AI conversational voice assistant for YatraIQ 5.0.
3. `3e033ad` — Add premium animated UI and connect core flows to the backend.

Work delivered across those commits and earlier uncommitted development:

- FastAPI backend with a single deterministic decision engine, SQLite persistence, Open-Meteo weather, OCR service, tourism planner, and benchmark runner.
- Sarvam AI integration for chat, speech-to-text, and text-to-speech using REST calls with `SARVAM_API_KEY`.
- Multi-turn stateless trip planner (origin, destination, budget) with train/flight/bus/car comparison.
- Premium animated Next.js UI with shared components, local cinematic images, dark/light theme, and 10 routes.
- Backend `/api/trip/compare` endpoint for the home page comparison form.
- Budget-parser fix for "no limit" so comparison reaches stage `ready`.
- STT upload switched to 16 kHz WAV (Sarvam rejected webm/opus).
- Encoding cleanup and `.gitignore` cleanup.
- Previous session reports: 37/37 pytest, typecheck/build passed, browser checks on all 10 routes.

**Important correction:** `PROGRESS.md`, `README.md`, and some docs still describe features and verification that do not match the current code (for example "19-function decision engine", "Strands", full OCR, and cloud-ready claims). Treat this audit as the current source of truth.

---

## 1. Project Overview

### 1.1 What the application does

YatraIQ 5.0 is a travel decision-support web app. It has two main product areas:

1. **Journey recovery intelligence.** It loads deterministic demo journeys (an Indian winter rail connection, an international flight connection, a multimodal tourism route), evaluates whether the connection is feasible under stated time bounds, shows a recommended action, lists feasible recovery options, explains rejected options, simulates delays, and stores decision history and alerts.
2. **Trip planning and travel assistant.** It compares train/flight/bus/car options between Indian cities with live weather, generates weather-aware itineraries, explores curated destinations, and provides a conversational assistant (YatraSaathi) with Sarvam AI chat and voice.

### 1.2 Passenger problem solved

When fog, snow, or delays hit, a passenger needs to know: *Can I still make my connection? What should I do now? What will I lose if I wait? What are my safe alternatives?* YatraIQ answers these with bounded feasibility, OptionDecay (how options disappear while waiting), Last Safe Switch deadlines, and constrained recovery options instead of a single point ETA.

### 1.3 Current technology stack

| Layer | Actual implementation |
| --- | --- |
| Frontend | Next.js 15.1.3 (App Router, Turbopack dev), React 19, TypeScript 5.7, Tailwind CSS 3.4, Framer Motion 11, Recharts 2.15, Zustand 5, Lucide icons |
| Backend | Python 3.13 environment, FastAPI, Uvicorn, Pydantic v2, httpx |
| Database | SQLite local file `yatraiq.db` (no cloud DB in local mode) |
| Weather | Open-Meteo current weather API (live) |
| Conversational AI | Sarvam AI `sarvam-105b-conversations` via REST (configured key present) |
| Local LLM | Ollama server running with `llama3.2:3b` and `qwen2.5-coder:7b`; used only as fallback when Sarvam fails |
| Speech | Sarvam `saaras:v4` STT and `bulbul:v3` TTS (live verified); browser Web Speech API fallback |
| OCR | Pillow image validation + pytesseract package; native `tesseract` binary is **not installed**, so real OCR does not run |
| Agent framework | `strands-agents` Python package installed, but **not used** (`strands_active: false`). Tool selection is a keyword-based allowlisted orchestrator. |
| Cloud infrastructure | AWS SAM `template.yaml` with Lambda handlers, API Gateway, DynamoDB, SNS, EventBridge ScheduleV2. **Not deployed.** |
| Frontend runtime API | Direct browser calls to FastAPI at `http://127.0.0.1:5050`; it does **not** go through Lambda or API Gateway |

### 1.4 Folder structure and major components

```
YatraIQ_5.0/
├── backend/
│   ├── main.py                 FastAPI app entrypoint and lifespan seeding
│   ├── config.py               .env loader and Settings
│   ├── api/routes.py           38 REST endpoints under /api
│   ├── domain/engine.py        Canonical decision engine (~1396 lines)
│   ├── domain/benchmark.py     8-scenario deterministic benchmark
│   ├── agents/yatrasaathi.py   AI orchestrator, 17 allowlisted tools, Sarvam/Ollama/fallback
│   ├── services/
│   │   ├── sarvam.py           Chat, STT, TTS REST adapter
│   │   ├── trip_planner.py     Stateless multi-turn planner and fare estimation
│   │   ├── ocr.py              AnnouncementLens parser + Tesseract wrapper
│   │   ├── weather.py          Open-Meteo client + exposure score
│   │   └── tourism.py          Curated destinations + itinerary generator
│   ├── fixtures/demos.py       Deterministic demo journeys
│   ├── handlers/aws_lambda.py  Lambda handlers (health, monitor, observation)
│   ├── adapters/aws_adapter.py DynamoDB/SNS/CloudWatch adapter (local skip mode)
│   ├── schemas/models.py       Pydantic models
│   └── storage/db.py           SQLite schema and persistence
├── apps/web/
│   ├── app/                    10 routes: /, /command, /explore, /planner, /assistant,
│   │                           /intelligence, /recovery, /trips, /capture, /lab
│   ├── components/             AppShell, Badges, DestinationCard, RouteVisualizer, ui/Premium
│   ├── lib/                    api.ts, store.ts, types.ts, images.ts
│   ├── public/images/          Local cinematic images
│   └── package.json            Scripts: dev (port 3005), build, start, typecheck
├── tests/test_decision_engine.py   37 tests (32 engine + integration/Lambda/OCR/benchmark)
├── fixtures/                   Synthetic sample train/flight announcement PNGs
├── docs/                       ARCHITECTURE, AWS_STATUS, DEMO_SCRIPT, FEATURES, LIMITATIONS, SECURITY, SUBMISSION
├── scripts/                    run_tests.py, smoke_api.py, generate_assets.py, package_zip.py
├── template.yaml               AWS SAM template
├── requirements.txt
├── .env / .env.example
├── yatraiq.db
├── test_results.json
└── benchmark_results.json
```

### 1.5 Entry points and startup commands

| Purpose | Command |
| --- | --- |
| Backend (FastAPI) | `cd /c/Projects/YatraIQ_5.0 && python -m uvicorn backend.main:app --host 127.0.0.1 --port 5050` |
| Frontend (Next.js) | `cd /c/Projects/YatraIQ_5.0/apps/web && npm run dev` → `http://localhost:3005` |
| Tests | `cd /c/Projects/YatraIQ_5.0 && python -m pytest -q --tb=short` |
| Test + benchmark script | `python scripts/run_tests.py` |
| Frontend checks | `npm run typecheck`, `npm run build` |
| AWS template validate | `sam validate --template-file template.yaml --region ap-south-1` |
| Windows quick start | `SETUP.bat`, `START_DEMO.bat` |

---

## 2. Complete Feature Audit

**Tally: 18 VERIFIED WORKING, 8 PARTIAL, 3 MISSING (of 29).**

| # | Feature | Classification | Implementation paths | Executed evidence | Remaining gap |
| --- | --- | --- | --- | --- | --- |
| 1 | Journey Command Centre | **VERIFIED WORKING** | `apps/web/app/command/page.tsx`; `backend/api/routes.py` (`/api/journeys/{id}`, `/inject-conflict-demo`); `apps/web/lib/store.ts` | Live GET detail returned full assessment; inject-conflict and refresh verified in an earlier browser session; route `/command` HTTP 200 | No fresh browser re-test in this audit |
| 2 | SignalTrust | **VERIFIED WORKING** | `backend/domain/engine.py: evaluate_signal_trust`; `apps/web/app/intelligence/page.tsx` | Tests 05, 06, 07, 15, 25, 26 passed; live response includes evidence, conflict, duplicates, stale counts | — |
| 3 | TransferIQ | **VERIFIED WORKING** | `backend/domain/engine.py: calculate_transfer_bounds` | Tests 04, 08, 09, 12, 13 passed; live `connection.transfer_bounds` present | Allowances are model assumptions, not provider data |
| 4 | ConnectProb | **VERIFIED WORKING** | `backend/domain/engine.py: assess_connection` | Tests 01, 02, 03, 07, 14, 24, 30 passed; live status FEASIBLE/UNCERTAIN/INFEASIBLE/UNKNOWN; synthetic grid in output | Name "ConnectProb" is not used in code/UI; probabilities are not real probabilities, only bounded feasibility labels |
| 5 | Feasibility Guardian | **VERIFIED WORKING** | `backend/domain/engine.py: validate_recovery_candidate`; `recovery` UI section | Tests 11, 16, 17, 18, 21, 22 passed; UI shows rejected list with reasons | — |
| 6 | FogShield | **VERIFIED WORKING** | `backend/domain/engine.py: compute_fogshield`; `intelligence` page | Test 23 passed; live matrix and shared exposure warning; test 32 weather exposure | Uses live current weather for destination; fog matrix scenarios are deterministic, not a forecast model |
| 7 | WaitWise | **VERIFIED WORKING** | `backend/domain/engine.py: compute_waitwise`; command/intelligence/recovery UI | Tests; live action `WAIT_AND_RECHECK` with headline and flip conditions | — |
| 8 | OptionDecay | **VERIFIED WORKING** | `backend/domain/engine.py: compute_option_decay`; intelligence charts | Tests 19, 20 passed; live 7 points; benchmark uses it | — |
| 9 | Last Safe Switch | **VERIFIED WORKING** | `backend/domain/engine.py: validate_recovery_candidate` (`minutes_to_last_safe_switch`) | Test 19; live recovery candidates expose LSS in minutes; UI shows it | Cutoff assumptions are synthetic, not provider booking cutoffs |
| 10 | RecoveryIQ | **VERIFIED WORKING** | `backend/domain/engine.py: rank_recovery_options`, `validate_recovery_candidate`; recovery UI | Tests on feasible/rejected candidates; live feasible/rejected/picks; live approve stale revision returned 409 | Ranking scores are heuristic; coverage of ranking modes is not unit-tested individually |
| 11 | DecisionTwin | **VERIFIED WORKING** | `backend/api/routes.py: /simulate`; `recovery` page sliders | Test 28 (simulation does not mutate); earlier browser run of simulation with toast; live simulate endpoint works | Not re-tested in browser this session |
| 12 | Plan Ladder | **VERIFIED WORKING** | `backend/domain/engine.py: build_plan_ladder`; intelligence page | Live plan ladder returned Plan A UNCERTAIN, B/C READY_TO_VERIFY, D ALWAYS_AVAILABLE | No dedicated unit test; values are derived from feasible candidates |
| 13 | JourneyGraph disruption ripple | **PARTIAL** | `backend/domain/engine.py: compute_ripple_impact`; command page "Downstream Impact" | Live `ripple` contains nodes, edges, commitments (2), recovery_comparison | UI lists commitments only; it does not draw or expose the graph nodes/edges; no dedicated test |
| 14 | Smart Data Request | **VERIFIED WORKING** | `backend/domain/engine.py: build_smart_data_requests`; command page | Live response returned 2 requests with routes; UI renders them | No dedicated unit test |
| 15 | AnnouncementLens with actual OCR | **PARTIAL — actual OCR not working** | `backend/services/ocr.py`; `capture` page | Live `/api/ocr/extract` on sample PNG returned `ocr_used: false`, empty text, notice "Tesseract OCR binary not installed"; text parser works (see Smart Capture) | Native `tesseract` binary missing on PATH. Real OCR on unseen images is **not functional**. Requires installing Tesseract |
| 16 | Smart Capture | **PARTIAL** | `apps/web/app/capture/page.tsx`; `/api/ocr/parse-text`, `/api/journeys/{id}/observations` | Text parse live returned service 12419, CNB, PF 11, 55 min delay, DELAYED; earlier browser flow confirmed fields and observation submission | Image upload does not extract text; it relies on the typed fallback; no live browser re-test this session |
| 17 | Change Watch | **MISSING** | None found | Grep for "Change Watch"/`change_watch` found nothing | Not implemented |
| 18 | Proactive journey monitoring | **PARTIAL** | `template.yaml` ScheduleV2 `rate(15 minutes)` → `monitor_handler`; `backend/handlers/aws_lambda.py` | Direct `monitor_handler({})` call returned 200 and recomputed Demo A with SKIPPED_LOCAL_MODE for DynamoDB/SNS; template validates | Nothing runs on a schedule locally or in cloud. Monitoring only happens when a user calls `/assess` or adds an observation |
| 19 | Resilience Stress Test | **VERIFIED WORKING** | `backend/domain/engine.py: run_resilience_stress_test`; `/stress-test`; lab page | Test `test_multimodal_demo_c_and_stress_test` passed; live endpoint returned 6 cases, rating STRONG | — |
| 20 | Regret Analysis | **MISSING** | None found | Grep for "regret" found nothing | Not implemented |
| 21 | AlertBrain | **VERIFIED WORKING** | `backend/domain/engine.py: generate_alerts`; SQLite alerts table; `/api/alerts`; command/lab UI | Tests 27 and benchmark duplicate check passed; live alerts returned 5; live assessment contained DECISION_WINDOW and CONFLICTING_SIGNAL alerts | No push/email delivery in local mode; SNS is local-skipped |
| 22 | Evidence Ledger | **VERIFIED WORKING** | SQLite `decisions` and `approvals` tables; `/api/journeys/{id}` history; lab UI | Test 29 (stale approval 409) passed; live history present; DB has decisions and alerts; revision changes only on confirmed valid observations (test_api_end_to_end_flow) | History is local only; no export UI |
| 23 | Journey Circle | **PARTIAL** | `backend/storage/db.py` share_links; `/api/share-links` endpoints; trips page generator | Live create → read returned journey name/status/headline; revoke worked | Creator can generate and revoke a token, but there is no frontend page for the recipient to open a shared link. Only raw GET API exists |
| 24 | Offline Journey Shield | **PARTIAL** | `apps/web/lib/store.ts` (`localStorage` snapshot), `AppShell.tsx` offline banner | Code stores snapshot and loads it only when `loadJourneys` fails; live app has no service worker or offline page cache | `refreshActive` errors do not fall back to cache; app shell and assets need network; no offline testing. Browser-dependent and unverified |
| 25 | RescueKit | **PARTIAL** | Plan D checklist in engine; "Stranded Passenger Mode (RescueKit)" card in recovery page; AI tool `generate_rescue_checklist` | Plan D always available in live assessment; AI tool selected by keyword; recovery card renders when no feasible options | Only a checklist/static card; no dedicated rescue workflow, contacts, or booking assistance |
| 26 | Travel Saathi (YatraSaathi) | **VERIFIED WORKING** | `backend/agents/yatrasaathi.py`; `/api/ai/chat` and `/api/ai/chat/stream`; assistant page | Live `/api/ai/chat` returned engine `SARVAM:sarvam-105b-conversations` for English and Hindi with tools called; earlier session verified SSE stream and quick replies | Name is YatraSaathi. Tool calling is keyword-based tool selection, not model function calling |
| 27 | CrowdSignal | **MISSING** | Only string `crowd-station-check` as a source_id in `backend/fixtures/demos.py`; no crowd logic | Grep for CrowdSignal/crowd in engine/UI found no feature | Not implemented |
| 28 | Multilingual voice assistant | **PARTIAL** | `backend/services/sarvam.py`, `/api/voice/stt`, `/api/voice/tts`, `apps/web/app/assistant/page.tsx` | Live Sarvam TTS returned WAV (`bulbul:v3`); uploading that WAV to STT returned Hindi transcript (`saaras:v4`, `hi-IN`); live Sarvam chat EN and HI; earlier session verified real mic → WAV → STT → chat → TTS in Chrome | Microphone capture not re-tested this session; no floating mic across screens; no spoken alerts outside assistant; default TTS speaker is `shubh` (no female voice UI choice); Hinglish chat not directly tested; language auto-detect not used by UI (it always sends a language code) |
| 29 | Benchmark evaluation | **VERIFIED WORKING** | `backend/domain/benchmark.py`; `/api/benchmark/run`; lab page; `benchmark_results.json` | Test `test_benchmark_executes_real_comparison` passed; existing executed report: 8 scenarios, baseline 50% invalid, YatraIQ 0% invalid, 100% evidence traceability, ~17 ms avg latency | Small self-authored synthetic scenario set with a simple strawman baseline. It is honestly labelled as deterministic benchmark, but it is not independent validation |

### 2.1 Features named in the request with no code at all

- **Change Watch**
- **Regret Analysis**
- **CrowdSignal**

These must not be claimed in the pitch, demo, README, or submission unless they are built.

---

## 3. AWS Integration Audit

### 3.1 Tool and credential status (verified)

| Item | Status | Evidence |
| --- | --- | --- |
| AWS CLI | Installed | `aws-cli/2.44.2` |
| AWS SAM CLI | Installed | `SAM CLI, version 1.175.0` |
| Docker | Installed and running | Docker 29.10.2; daemon running |
| AWS credentials in environment | **Not present** | `env | grep -c '^AWS_'` = 0; no `AWS_MODE` in `.env`; backend reports `aws_credentials_detected_in_env: false` |
| Python for SAM runtime | Host Python is 3.13.3; template requires `python3.12` | `sam build` failed validation |

### 3.2 Service-by-service status

| AWS service / component | Current status | Evidence and detail |
| --- | --- | --- |
| AWS SAM template | **Configured, validated** | `sam validate --template-file template.yaml --region ap-south-1` passed basic validation; `sam validate --lint` also passed |
| SAM build | **Failed on this machine** | Host build failed: no Python 3.12 on PATH. `sam build --use-container` started pulling `public.ecr.aws/sam/build-python3.12:latest-x86_64` but timed out after ~295 s during image pull; `.aws-sam/build` was empty. Docker has only Python 3.13 Lambda images cached |
| Local Lambda execution | **Executed directly in Python, not through SAM runtime** | `health_handler({})` → 200; `monitor_handler({})` → 200; `observation_handler` rejected invalid payload. This proves handler logic runs; it is not a SAM/Docker Lambda emulation |
| Local API Gateway | **Not run** | No `sam local start-api` evidence; blocked by failed SAM build |
| DynamoDB Local | **Not installed/used** | No DynamoDB Local process or container. Local app uses SQLite. Adapter returns `SKIPPED_LOCAL_MODE` |
| AWS Strands Agents | **Installed but not executing** | `strands` and `strands_agents` importable; `/api/ai/status` returns `strands_package_installed: true`, `strands_active: false`; no Strands code path |
| Amazon Bedrock | **Disabled, untested** | `ENABLE_BEDROCK=false`; no credentials; no invocation |
| EventBridge Scheduler | **Configured in template only** | `ScheduleV2` `rate(15 minutes)` calls `monitor_handler`. Not deployed and not running locally |
| SNS notifications | **Code exists, local-skipped, untested in cloud** | `publish_material_alert` checks `AWS_MODE` and topic ARN; returns `SKIPPED_LOCAL_MODE`; no topic ARN configured |
| CloudWatch | **Local structured logging only** | `log_structured_event` writes JSON to Python logger. No CloudWatch agent/API verified |
| AWS Amplify | **MISSING** | No Amplify config or references anywhere in repo |
| Cloud deployment template | **Exists, never deployed** | `template.yaml`: 3 Lambda functions, API Gateway routes `/health` and `/observations`, DynamoDB table, SNS topic, EventBridge schedule, outputs. No stack was created |

### 3.3 Does the frontend use the SAM-backed Lambda API?

**No.** The frontend calls FastAPI directly:

- `apps/web/lib/api.ts`: `API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:5050"`.
- No `execute-api`, Lambda, or API Gateway URL is used anywhere in the frontend.
- The running backend is Uvicorn/FastAPI with SQLite, not Lambda.

### 3.4 What can be demonstrated without cloud credentials

1. `sam validate --lint` on the template.
2. Direct invocation of `health_handler`, `monitor_handler`, and `observation_handler` from Python.
3. Local structured JSON log output.
4. Honest status screen in `/lab` showing local mode and skipped DynamoDB/SNS.
5. After fixing SAM build (install Python 3.12 or use a matching runtime/container), `sam local invoke` and `sam local start-api` can be demonstrated without AWS credentials.

What **cannot** be demonstrated without credentials: real EventBridge schedules, real DynamoDB persistence, real SNS delivery, real CloudWatch logs, Bedrock, Amplify hosting, or a deployed API Gateway URL.

---

## 4. AI and Agentic Capabilities

| Question | Answer | Evidence |
| --- | --- | --- |
| Which LLM is actually running? | **Sarvam AI `sarvam-105b-conversations`** | Live `/api/ai/chat` returned `engine: SARVAM:sarvam-105b-conversations`; `/api/ai/status` mode `SARVAM_AI`; key length 36 present in `.env` |
| Is Ollama integrated and working? | **Integrated and server reachable; not used while Sarvam succeeds** | `ollama` server returned `llama3.2:3b` and `qwen2.5-coder:7b`; `_check_ollama_status` returns available. `answer_query` tries Sarvam first, then Ollama, then deterministic fallback. No live request exercised Ollama because Sarvam answered |
| Are Strands Agents genuinely executing or merely installed? | **Merely installed** | `strands_active: false`; no Strands usage in the request path |
| Which tools can the AI agent call? | 17 allowlisted read-only tools: `get_journey_status`, `get_weather`, `get_evidence`, `assess_connection`, `get_transfer_estimate`, `get_decision_window`, `get_option_decay`, `compare_alternatives`, `evaluate_wait_or_switch`, `simulate_scenario`, `get_ripple_impact`, `get_conditional_plans`, `suggest_itinerary`, `estimate_travel_budget`, `get_saved_destinations`, `generate_family_update`, `generate_rescue_checklist` | `backend/agents/yatrasaathi.py: ALLOWLISTED_TOOLS`; live `/api/ai/chat` returned `tools_called` |
| Does it access current journey data and evidence? | **Yes**, when a journey is loaded/passed | Live calls returned tool output from the active demo journey, including connection status, OptionDecay simulation, and weather |
| Does the agent reason over recovery alternatives? | **Yes, via grounded tools** | Keywords for wait/alternative trigger `compare_alternatives`, `get_option_decay`, `simulate_scenario`; outputs are injected into the prompt and returned |
| Does it preserve deterministic feasibility checks and passenger approvals? | **Yes** | The AI path is read-only. It never mutates journeys. Approvals require the `/approve` endpoint with revision check and unverified-booking acknowledgment; test 29 passed, live stale approval returned 409. Feasibility is computed by the engine, not the LLM |
| Are responses generated dynamically or through templates? | **Both** | Sarvam generates the final chat reply dynamically in live mode. The deterministic fallback and planner drafts are templates. The planner always computes its plan deterministically; Sarvam rewrites the reply when configured |
| What happens when the model is unavailable? | **Graceful degradation** | Sarvam exceptions are caught; then Ollama is tried; then `_format_grounded_fallback` uses deterministic EN/HI/Hinglish templates. Tests cover the deterministic fallback (`test_31`). Live outage of Sarvam was not simulated in this session |

**Critical notes:**

- "Tool calling" here means **keyword-based intent routing in Python**, not LLM function calling. The model receives pre-selected `TOOL_OUTPUTS`; it cannot choose arbitrary tools.
- The "do not invent" rule for Sarvam is enforced by a system prompt only. There is no post-validation that the LLM reply contains only numbers from tool output.
- Agentic depth is limited: no memory beyond the last 8–10 chat turns passed by the client; no autonomous planning loop; no persistent session state.

---

## 5. Multilingual Voice Assistant

| Capability | Status | Evidence |
| --- | --- | --- |
| Microphone input | **Implemented, not re-tested this session** | `apps/web/app/assistant/page.tsx` uses `getUserMedia` + WebAudio `ScriptProcessor` to record 16 kHz mono WAV; falls back to Web Speech API. Code inspection only this audit |
| Speech-to-text | **VERIFIED WORKING (API)** | Uploaded a generated WAV to `/api/voice/stt`; returned transcript + `SARVAM:saaras:v4`, `language_code: hi-IN` |
| Hindi support | **VERIFIED WORKING** | Live chat in Hindi mode returned Devanagari reply from Sarvam; STT returned Hindi transcript |
| English support | **VERIFIED WORKING** | Live English `/api/ai/chat` returned English reply with tool trace |
| Hinglish support | **PARTIAL** | TTS in `hinglish` returned audio; planner and fallback have Hinglish templates; live Hinglish chat reply not directly compared for quality |
| Language detection | **Available in API, not used by UI** | STT with `language_code=unknown` returned `language_code: hi-IN`. Frontend sends a fixed language code per selected language; it does not call STT with `unknown` unless the user selects a non-Sarvam language |
| Spoken responses | **VERIFIED WORKING (API + code)** | Sarvam TTS `/api/voice/tts` returned HTTP 200 with WAV base64 (`bulbul:v3`); assistant plays it and falls back to `speechSynthesis` |
| Female voice availability | **Not exposed/verified** | Default speaker is `shubh`; speaker can be changed only via `SARVAM_TTS_SPEAKER` env. No voice picker in the UI. Female voice not tested |
| Contextual follow-up questions | **Implemented, not live-tested** | Planner re-parses history from frontend; general Q&A passes last 8 turns. No live multi-turn Hinglish test was run |
| Journey-aware assistance | **VERIFIED WORKING** | Live `/api/ai/chat` with `journey_id` called `get_journey_status`, `assess_connection`, `evaluate_wait_or_switch`, `get_weather` and answered from the demo journey |
| Floating microphone across screens | **MISSING** | `AppShell` only has an "Ask AI" link/button to `/assistant`. No floating mic component |
| Spoken alerts | **MISSING** | `speechSynthesis`/TTS exists only in the assistant page. Alerts on command/lab pages are visual only |
| Fallback to text | **VERIFIED WORKING** | Chat textarea, quick replies, and error toasts work without voice; browser speech is optional. Error path prompts user to type |

**Honest summary:** Genuine Sarvam STT and TTS are working on the backend and were proven with an audio round trip. Real microphone capture is implemented and was reported verified earlier in Chrome, but was not re-tested in this audit. "Multilingual voice assistant" as a full product (floating mic, spoken alerts, female voice selection, language auto-detection in the UI) is **PARTIAL**.

---

## 6. Data and Decision Intelligence

### 6.1 Real vs simulated data

| Data | Status | Detail |
| --- | --- | --- |
| Open-Meteo weather | **REAL / LIVE** | Live `/api/weather` for Kanpur returned `status: AVAILABLE`, `data_mode: LIVE`, `source: Open-Meteo`, clear sky, 17.5 °C at 2026-12-19T18:15. Live compare plan included LIVE weather |
| Sarvam chat/STT/TTS | **REAL** | Live calls succeeded with the configured key |
| Railway/flight schedules, delays, platforms | **SIMULATED** | `backend/fixtures/demos.py` deterministic demo data. No official railway/airline APIs, no scraping. `docs/LIMITATIONS.md` states this honestly |
| Fares and durations in planner | **ESTIMATED (calculated formulas)** | `trip_planner.py` computes from haversine distance and fixed formulas; not live fares |
| Tourism destinations | **ESTIMATED / CURATED** | Static curated list in `tourism.py`; response marked ESTIMATED |
| Announcement demo images | **SYNTHETIC** | `fixtures/sample_*.png` |
| Candidate recovery availability | **SIMULATED / REQUIRES_VERIFICATION** | Candidates have availability status and `REQUIRES_VERIFICATION` where unknown; the app does not claim seat availability |
| Benchmark scenarios | **SYNTHETIC** | 8 scenarios created inside `benchmark.py` for Demo A |
| User/confirmed observations | **PASSENGER_OBSERVED** | Typed/confirmed inputs from Smart Capture |

### 6.2 Specific questions

- **Is real weather integrated?** Yes, Open-Meteo current weather is live. It is used for destination weather and in trip comparison. Note: weather exposure does not automatically create confirmed transport delays.
- **Is railway data legally obtained or simulated?** Simulated. No restricted site scraping is present. This is the legal choice, but it means the app is not a live train tracker.
- **Does AnnouncementLens perform genuine OCR on previously unseen images?** **No.** The OCR pipeline exists and Pillow validates images, but the Tesseract binary is missing. Live upload of the sample PNG returned `ocr_used: false` and no text. Only the text parser works.
- **Are recommendations calculated dynamically?** Yes, by `engine.py` for journey decisions; by formulas for trip planner fares. The assistant's text may be LLM-generated, but numbers come from tool outputs.
- **Are alternative journeys checked for feasibility?** Yes. Tests 11, 16, 17, 18, 19, 21, 22 confirm reachability, hub, budget, accessibility, deadline, and booking-verification checks. Live recovery shows feasible and rejected lists with reasons.
- **Does the system avoid inventing train availability or booking confirmation?** Yes in engine and API: unverified bookings require acknowledgment; approve returns a disclaimer that no booking happened; family message is clearly a draft. Weakness: LLM output is constrained by prompt rules, not by a strict post-check.
- **Is data persisted across restarts?** Yes for SQLite: journeys, observations, decisions, alerts, approvals, itineraries, saved destinations, profile, share links. Verified by reopening a temporary SQLite file (`journeys 3`, profile `AuditCheck` persisted) and by existing DB counts (3 journeys, 4 observations, 4 decisions, 5 alerts, 7 itineraries, 2 saved destinations). Not persisted: assistant chat messages on the server, weather cache in memory, notifications.

---

## 7. UI and User Experience

### 7.1 Live checks performed this audit

- All 10 routes returned HTTP 200 on `http://localhost:3005`: `/`, `/command`, `/explore`, `/planner`, `/assistant`, `/intelligence`, `/recovery`, `/trips`, `/capture`, `/lab`.
- `npm run typecheck` exited 0.
- `npm run build` exited 0 and generated 13 static routes (10 app routes + `_not-found` + others).
- Note: after running `next build` while the dev server was active, the dev server returned 500 for all routes. Killing the stale server and restarting `npm run dev` restored HTTP 200. This is an operational risk for demos.

### 7.2 Earlier-session visual evidence (not re-viewed in this audit)

- Desktop 1440×900 and mobile 390×844 screenshots were reviewed earlier for home, command, assistant, recovery, intelligence, and lab. Reported: dark navy theme, serif headings, hero image, cards, sliders, chips, no horizontal overflow.
- This audit did not take new screenshots or click through the UI.

### 7.3 Assessment

| Area | Assessment |
| --- | --- |
| Visual quality | Strong for a hackathon: shared premium components, local cinematic images, consistent cards and status badges, meaningful use of Framer Motion. Not re-verified visually this audit |
| Responsiveness | AppShell has desktop nav, mobile drawer, and bottom mobile nav; earlier checks reported no horizontal overflow on key pages |
| Navigation | 10 routes reachable; desktop and mobile nav present. "Ask AI" is a link, not a global voice control |
| Accessibility | Some `aria-label` attributes, alt text on images, semantic labels on inputs. No skip link found, no focus trap evidence for the drawer, no full contrast/keyboard audit. Not accessibility-certified |
| Animations | Framer Motion reveal/presence and CSS motion; moderate use, aligned with the premium brief |
| Loading states | Skeleton/pulse blocks on command, intelligence, recovery; buttons show busy text; assistant shows streaming and "Thinking…" |
| Error handling | Toast system and API error messages on most pages; assistant catches stream errors. Gaps: intelligence/recovery show an indefinite pulse skeleton if API fails; offline fallback only on initial load |
| Mobile experience | Mobile bottom nav and stacked grids; not visually re-verified this audit |
| Voice interaction | Available only on `/assistant`; no floating mic or spoken alerts elsewhere |
| First-time passenger ease | Home page explains the value and has a good demo button. But many advanced terms (SignalTrust, OptionDecay, FogShield, Plan Ladder) are dense for a first-time passenger; onboarding/help is minimal |

### 7.4 Broken, incomplete, or misleading UI items found

1. **Home compare form ignores Date and Travellers.** `apps/web/app/page.tsx` collects `date` and `passengers`, but `compare()` sends only origin, destination, budget, mode, language to `/api/trip/compare`. Those inputs do nothing.
2. **Image upload in Smart Capture does not perform OCR.** It shows a toast that typed fallback is used and optional fallback text can populate fields, but users expecting photo → text will not get it without Tesseract installed.
3. **Journey Circle token has no recipient page.** Only raw API GET is available.
4. **Floating mic and spoken alerts are absent.**
5. **Voice controls only appear after the Sarvam status call.** If the backend is down, status stays null and browser speech fallback path is chosen; acceptable, but not obvious.
6. **Lab benchmark chart hardcodes baseline values** for "Feasible Coverage %" (50) and "Evidence Trace %" (0) that are not present in `benchmark_results.json`. The "Invalid Rec. %" bars are real. This can look fabricated to a judge.
7. **Docs/FEATURES claims exceed code** for some named features (CrowdSignal, Change Watch, Regret Analysis are absent; "AnnouncementLens actual OCR" is not working here).
8. **Dev server after production build** returns 500 until restarted.

---

## 8. Testing and Reliability

### 8.1 Commands run and actual results

| Check | Command | Result |
| --- | --- | --- |
| Backend unit/integration tests | `cd /c/Projects/YatraIQ_5.0 && python -m pytest -q --tb=short` | **37 passed, 1 warning, 22.99 s** (exit 0). Warning: Starlette TestClient anyio deprecation |
| Existing stored test report | `test_results.json` | `exit_code: 0`, `passed: 37`, `failed: 0`, total 37; timestamp 2026-12-18T19:44:43Z |
| Frontend typecheck | `cd apps/web && npm run typecheck` | **exit 0** |
| Frontend production build | `cd apps/web && npm run build` | **exit 0**, 13 static pages |
| Live route smoke test | `curl http://localhost:3005/<route>` for 10 routes | All **200** after dev server restart |
| Live backend health | `curl http://127.0.0.1:5050/api/health` | 200 |
| Live compare | `GET /api/trip/compare?origin=Delhi&destination=Lucknow&mode=train&language=en` | stage `ready`, best `train`, weather `LIVE`, options train/flight/bus/car |
| Live weather | `GET /api/weather?lat=26.4499&lon=80.3319&name=Kanpur` | `AVAILABLE`, LIVE, Open-Meteo, 17.5 °C |
| Live Smart Capture text parse | `POST /api/ocr/parse-text` | Relevant true, service 12419, CNB, PF 11, 55 min, DELAYED, matched leg |
| Live OCR image upload | `POST /api/ocr/extract` with sample PNG | `ocr_used: false`, empty text, Tesseract-missing notice → **OCR not working** |
| Live AI chat English | `POST /api/ai/chat` journey demo | 200, `SARVAM:sarvam-105b-conversations`, 4 tools, grounded reply |
| Live AI chat Hindi | `POST /api/ai/chat` language hi | 200, Sarvam reply in Hindi, tools include `simulate_scenario` |
| Live TTS | `POST /api/voice/tts` text "Delhi se Lucknow ka train option batao" hinglish | 200, `audio/wav`, `bulbul:v3`, ~101 KB WAV |
| Live STT | `POST /api/voice/stt` with that WAV | 200, transcript "दिल्ली से लखनऊ का ट्रेन ऑप्शन बताओ।", `saaras:v4`, `hi-IN` |
| Live STT error path | `POST /api/voice/stt` with no file | 422 validation error |
| Live stress test | `GET /api/journeys/demo-in-winter-rail/stress-test` | 6 cases, rating STRONG |
| Live stale approval | `POST /api/journeys/demo-in-winter-rail/approve` expected_revision 999 | 409 |
| Live share link | create → read → revoke | Created token, read returned status/headline, revoke succeeded |
| DB persistence | Reopen temporary SQLite DB in separate `LocalDatabase` instances | 3 demo journeys persisted; profile update persisted |
| SAM validate | `sam validate --template-file template.yaml --region ap-south-1` | Valid |
| SAM validate lint | `sam validate --lint ...` | Valid |
| SAM build (host) | `sam build --template-file template.yaml` | **Failed**: no Python 3.12 on PATH |
| SAM build (container) | `sam build --template-file template.yaml --use-container` | **Timed out while pulling python3.12 image**; no build output |
| Lambda handlers direct | Python call `health_handler`, `monitor_handler`, `observation_handler` | health 200; monitor 200 with DynamoDB/SNS SKIPPED_LOCAL_MODE; observation rejected invalid payload |
| Browser E2E (automated) | None exists | **No Playwright/Cypress suite** |
| Browser checks | Earlier session manual Chromium | Earlier session verified all 10 routes, compare, explore save, planner, command, recovery simulation, capture click, intelligence charts, assistant stream/TTS, mobile/desktop overflow. **Not repeated this audit** |

### 8.2 Coverage gaps in pytest

Tested by pytest: engine functions, demo A/B/C, OCR **text parser**, Lambda health/monitor handler, API health, journeys list/detail, observations, simulate, approve stale 409, itinerary generate/list/delete, AI chat, demo reset, benchmark.

**Not covered by pytest** (manually curl-tested in this audit where marked):

- `/api/ocr/extract`, `/api/ocr/parse-text`, `/api/ocr/status` — curl-tested
- `/api/voice/stt`, `/api/voice/tts` — curl-tested (roundtrip)
- `/api/ai/chat/stream` — earlier session only
- `/api/ai/status`, `/api/system/status`, `/api/alerts` — curl-tested
- `/api/weather` — curl-tested
- `/api/trip/compare` — curl-tested
- `/api/tourism/destinations`, destination detail — not tested this audit
- `/api/itineraries/generate` with weather and error cases — basic test only
- `/api/saved-destinations` add/remove — earlier session and live list; add/remove not re-run
- `/api/profile` PUT — persistence checked via DB layer; live GET checked
- `/api/share-links` create/read/revoke — curl-tested
- `/api/journeys` create, `/assess`, `/stress-test`, `/inject-conflict-demo` — stress curl-tested; create/assess/inject via earlier browser
- `/api/benchmark/run` route — earlier session; benchmark function tested
- `/api/fixtures/sample-image/{kind}` — image used earlier; not re-checked
- Frontend unit tests — none
- E2E tests — none
- Offline behavior tests — none
- Mic capture tests — none

### 8.3 Reliability risks

- Dev server and production build share `.next`; running build during dev broke the running dev server (500) until restart.
- Backend `CORS` allows all origins with wildcard appended; fine for local demo, not production.
- FastAPI runs without `--reload`; backend edits need restart.
- Next.js 15.1.3 has a known npm advisory (noted in PROGRESS); update before public deployment.
- Weather API uses a 5 s timeout with no retries; falls back to ESTIMATED exposure.
- Sarvam calls block threadpool workers up to 25–45 s; not load tested.
- LLM response is not strictly validated against tool outputs.

---

## 9. Competitive Differentiation

### 9.1 Five strongest differentiators

1. **OptionDecay + Last Safe Switch:** shows how many feasible backups remain at +0/+5/+10/+15/+20/+30/+60 minutes and when each backup physically expires. Most apps only show current delays.
2. **SignalTrust evidence envelope:** detects conflicting, stale, duplicate, out-of-order, and wrong-station observations, then gives a bounded arrival window instead of one ETA.
3. **Constrained Recovery Feasibility with audit trail:** checks reachability, hub, budget, accessibility, hard deadlines, and booking verification, and shows why rejected options fail. Approval is revision-guarded.
4. **DecisionTwin + Plan Ladder + FogShield together:** isolated what-if simulation, layered Plan A–D checklists, and correlated weather exposure across alternatives. This is a coherent "what should I do now" package.
5. **Grounded multilingual assistant with real Sarvam voice + Smart Capture confirmation gate:** live EN/HI chat, real TTS/STT, and passenger-confirmed observations that advance the journey revision. The deterministic engine stays the source of truth.

### 9.2 Features that genuinely solve passenger problems

- Bounded connection feasibility and clear next action (WaitWise).
- Expiring-option visibility (OptionDecay / Last Safe Switch).
- Rejected-alternative transparency and "verify booking" warnings.
- Live weather integrated with route comparison.
- Manual confirmation before changing journey state.
- Read-only assistant that does not invent bookings.

### 9.3 Features that are unnecessary or repetitive

- Ten routes for a 3-minute demo is too many; `/command`, `/intelligence`, `/recovery`, and parts of `/assistant` overlap.
- Journey Circle token generator with no recipient page adds surface area without a complete loop.
- RescueKit as a static checklist is thin compared with the rest.
- Tourism explorer and itinerary builder broaden the pitch but dilute the winter-disruption story; they are not needed for the core demo.
- Plan Ladder, FogShield, and Smart Data Requests are all shown on one screen; a judge may see density instead of clarity.

### 9.4 Technical innovations worth highlighting to judges

- One canonical deterministic engine shared by REST, DecisionTwin, Lambda handlers, assistant tools, and benchmark.
- Explicit data provenance on every record (LIVE, CACHED, SIMULATED, ESTIMATED, PASSENGER_OBSERVED).
- Revision-based optimistic concurrency for recovery approvals (409 on stale approval).
- Allowlisted read-only tool orchestration grounded in engine output.
- Real-time SSE streaming with meta/tool trace and Sarvam voice.

### 9.5 Weaknesses that could reduce winning chances

- AWS is only a template and direct handler code; no cloud execution and frontend bypasses it. In an AWS-focused hackathon this is the biggest gap.
- Strands Agents is installed but unused; if judges expect Strands, the claim is weak.
- Actual OCR is broken on this machine, so the "scan announcement" demo step fails.
- Three requested features (Change Watch, Regret Analysis, CrowdSignal) are absent.
- Schedules/fares are simulated/estimated; benchmark is self-authored and small.
- No automated E2E tests; browser verification is manual.
- No LICENSE file or AI-tool disclosure; docs overstate some capabilities.
- Dense UI and 10 screens can confuse a first-time user.

### 9.6 Benchmark methodology

- **What it does:** runs 8 deterministic scenarios on Demo A. The baseline averages conflicting ETAs and uses a fixed 10-minute transfer, then recommends continue if slack ≥ 0. YatraIQ runs the full engine with a synthetic observation set, extra duplicate observation, and simulation parameters.
- **Reproducibility:** yes. Run `python -c "from backend.domain.benchmark import run_benchmark; print(run_benchmark())"` or `POST /api/benchmark/run`; results write to `benchmark_results.json`. Stored result: baseline 4/8 invalid (50%), YatraIQ 0/8 invalid, feasible coverage 100%, option preservation 100%, duplicate alerts 0, evidence traceability 100%, average latency 17.0 ms (single-run local timing).
- **Honest labeling:** the JSON label says "EXECUTED_DETERMINISTIC_BENCHMARK (Point-ETA average baseline vs YatraIQ 5.0)" and the lab page shows the label. Good.
- **Limits:** 8 scenarios are authored in the same codebase, so the benchmark can be biased toward the engine's logic. The baseline is a simple strawman, not a commercial product. Latency is a single local run. The lab chart's Baseline values for "Feasible Coverage %" (50) and "Evidence Trace %" (0) are hardcoded, not from the report. Treat any performance claim as "on our synthetic 8-scenario test set", not general performance.

---

## 10. Winter Hacks Readiness

### 10.1 Advisory scores (my assessment, not official judge scores)

| Criterion | Score /10 | Justification |
| --- | --- | --- |
| Idea and impact | **8.5** | Clear, real winter-travel problem with a sharp question ("What should I do now, how certain, what do I lose if I wait?"). Strong framing and useful features. |
| AWS integration | **4.0** | Good template design (Lambda + API Gateway + DynamoDB + SNS + EventBridge) and shared handlers, but no deployed resource, no local SAM runtime proven, DynamoDB Local unused, frontend bypasses AWS, Strands unused, Bedrock disabled. For an AWS hackathon this is thin evidence. |
| Design and usability | **8.0** | Premium reusable UI, responsive shell, clear master-detail flows, strong visual polish from earlier screenshots. Deduct for density, unused form fields, no floating mic, missing recipient share page, and unverified current visuals. |
| Technical execution | **7.0** | Deterministic engine is the strongest part: 37 passing tests, real reasoning checks, real Sarvam STT/TTS/chat, live weather. Deduct for missing claimed features, no real OCR here, keyword tool routing, no E2E tests, benchmark limitations, and dev-server fragility. |
| Demo quality | **7.0** | Demo script is tight and realistic; live compare, assistant, voice, recovery, stress test work. Risk: capture OCR step fails without Tesseract; AWS cannot be shown live; 10 routes can waste demo time; must carefully reset demo state. |

**Advisory total: ~34.5 / 50 (about 6.9 / 10).** Strong product and story; AWS execution is the main score limiter.

### 10.2 Compliance checks

| Item | Finding | Action needed |
| --- | --- | --- |
| Repository history | Only 3 commits, all 2026-12-19 on `main`, no remote configured (`git remote -v` empty). No earlier history in this repo. | Confirm the submitted repo is the intended one and push to the official platform if required |
| Event-window compliance | Cannot be verified from this repo alone. All commits are dated 2026-12-19. Earlier work is not represented in git history. | Check official Winter Hacks 2026 rules for allowed start date and commit evidence; keep dated evidence if required |
| Student verification | No student verification evidence in repo | Complete whatever student verification the event portal requires (e.g., student ID/email) |
| Open-source attribution | No `LICENSE` file in project. Dependencies are declared in `package.json` and `requirements.txt` (MIT/Apache/BSD-style OSS). Local hero/destination images have no source attribution file. Sarvam AI, Open-Meteo, and AWS usage are mentioned. | Add a `LICENSE`, a third-party notice/attribution section, and image source/license notes |
| AI-tool disclosure | No mention of Devin, ChatGPT, Antigravity, or FreeBuff anywhere in README/docs | Add an honest AI-assistance disclosure section if event rules require it |
| Official rules check | `docs/SUBMISSION.md` itself says to verify rules on the portal | Verify deadline, mandatory AWS usage, team size, and submission fields on the official portal |

---

## 11. Final Improvement Roadmap

### P0 — Essential before submission

| # | Current problem | Proposed solution | Est. time | Dependencies | Expected impact | Exact action required from you |
| --- | --- | --- | --- | --- | --- | --- |
| P0-1 | Real OCR is not running; Smart Capture image demo fails | Install Tesseract for Windows (UB Mannheim build), ensure `tesseract` is on PATH or set `TESSERACT_CMD` in `.env`, restart backend, test uploading a new unseen announcement image | 15–30 min | Admin install permission; internet download | Restores AnnouncementLens "actual OCR" claim and fixes a demo step | Install Tesseract (or approve install), set `TESSERACT_CMD` if needed, tell me the path, then I can retest |
| P0-2 | AWS is template-only and frontend bypasses it | Choose one: (A) Deploy SAM stack to your AWS account in `ap-south-1` with a budget alarm and point frontend `NEXT_PUBLIC_API_URL` to API Gateway, or (B) keep local only but fix `sam build` (install Python 3.12 or change runtime to python3.13 in template) and demo `sam local invoke` / local API Gateway | 1–3 h | Your AWS credentials and cost approval (A), or Python 3.12 install / template runtime change (B) | Largest score increase for an AWS hackathon | Tell me whether you approve cloud deploy with a budget limit, or local SAM only. Do not share keys in chat |
| P0-3 | Docs overstate features; no LICENSE; no AI disclosure | Add `LICENSE`, third-party notices, image sources, and an "AI tools used" section. Update README/FEATURES/PROGRESS to state what is verified, what is simulated, and what is missing (remove CrowdSignal/Change Watch/Regret claims) | 30–45 min | Your confirmation of team/event disclosure rules | Prevents judge trust loss; fixes compliance | Confirm the license you want (MIT recommended), team details, and whether the event requires AI-tool disclosure |
| P0-4 | Dev server returns 500 if `next build` runs while dev is running; startup can be fragile | Document the exact clean start sequence; add a `scripts/start_demo.sh`/bat that kills port 3005/5050, starts backend, waits for health, starts frontend, opens browser; never run `next build` during the live demo | 20–30 min | None | Reliable live demo | Approve me adding a startup script and updating the demo checklist |
| P0-5 | Home compare ignores Date and Travellers | Either wire date/passengers into API and display them, or remove those fields | 20–30 min | Product decision on whether compare should use date/passengers | Removes a visible non-functional input | Tell me whether to wire them or remove them |
| P0-6 | Submission checklist not verified | Check official portal: deadline, event window, student verification, repo/commit requirement, demo video link, AWS requirement | 15–30 min | Your event account | Prevents disqualification | Complete portal checks and send me the required fields |

### P1 — High-impact improvements

| # | Current problem | Proposed solution | Est. time | Dependencies | Expected impact | Exact action required from you |
| --- | --- | --- | --- | --- | --- | --- |
| P1-1 | Journey Circle link has no recipient page | Add `/share/[token]` read-only page that calls `GET /api/share-links/{token}` and shows status, headline, expiry; show copyable URL in `/trips` | 45–60 min | None | Completes the sharing story for the demo | Approve adding the page |
| P1-2 | No floating mic or spoken alerts on other screens | Add a compact floating "Ask YatraSaathi" mic button in `AppShell` that opens/focuses `/assistant` and optionally speaks high-severity alerts when enabled | 1–2 h | Voice UI changes; user consent for audio | Matches the "voice-first companion" pitch | Confirm whether spoken alerts should be opt-in |
| P1-3 | Offline Shield is shallow | Add a service worker/app-shell cache and use cached assessment when `refreshActive` fails; show clear offline badge and "last updated" time | 1.5–2.5 h | Next.js PWA setup | Makes offline claim real | Approve offline/PWA work |
| P1-4 | Weak pytest API coverage | Add tests for voice endpoints (mocked httpx), OCR extract/parse, `/api/trip/compare`, saved destinations, profile, share-links, alerts, `/stress-test`, `/ai/status`, `/system/status`, `/ocr/status` | 1–2 h | None | Raises QA confidence and test count | Approve adding tests |
| P1-5 | No browser E2E | Add a small Playwright smoke suite for 10 routes + compare + assistant stream + capture confirm flow | 2–3 h | Playwright install | Repeatable UI evidence for demo and submission | Approve installing Playwright |
| P1-6 | Lab benchmark chart has hardcoded baseline bars | Use fields from `benchmark_results.json` only; add baseline evidence trace/coverage measurements or remove those bars | 20–30 min | None | Honest, reproducible charts | Approve chart fix |
| P1-7 | Female voice not selectable; Hinglish multi-turn not tested | Add speaker selector (`shubh`, `anushka`, etc. per Sarvam) with a default; test live Hinglish follow-up flow; use STT `language_code=unknown` when language is "Auto" | 45–90 min | Sarvam speaker names verified against API | Better voice demo and language detection | Tell me the preferred voice and whether to add "Auto detect" language |
| P1-8 | Benchmark is small and self-authored | Expand to 20–30 scenarios with documented ground truth, separate baseline rationale, and report uncertainty; keep label honest | 1–2 h | None | More credible technical claim | Approve benchmark expansion |
| P1-9 | Agent tools are keyword-routed, not LLM function calling | Either implement real tool calling with Sarvam/Ollama function schemas, or clearly label it "deterministic tool routing + LLM explanation" | 2–6 h | Sarvam tool-calling support; testing | Stronger "agentic" story | Decide whether to invest time or disclose accurately |
| P1-10 | No cloud AWS runtime in demo | If not deploying, record a short optional video of `sam local invoke` (after build fix) and label cloud as pending; do not claim live cloud | 30–60 min | P0-2 | Honest AWS evidence | Record or approve recording |

### P2 — Optional enhancements

| # | Current problem | Proposed solution | Est. time | Dependencies | Expected impact | Exact action required from you |
| --- | --- | --- | --- | --- | --- | --- |
| P2-1 | Change Watch, Regret Analysis, CrowdSignal missing | Implement only if rules/score require them; otherwise remove from any feature list | 3–8 h | Data sources for crowd/regret; design | New differentiators, but high effort | Tell me if any judge brief explicitly requires them |
| P2-2 | No authentication/multi-user | Add auth only for a deployed demo; not needed for local hackathon demo | 2–4 h | Deployment platform | Production readiness | Decide if deploying publicly |
| P2-3 | Static SVG route visualizer (no real map) | Keep SVG; optional map tiles are not necessary | 2–4 h | Map provider key | Minor visual upgrade | None |
| P2-4 | Assistant chat history not persisted | Store sessions in SQLite if demo needs resume | 1–2 h | Schema change | Small UX gain | None |
| P2-5 | Ops polish | Pin `next` to a patched 15.x, add error boundary pages, add structured request logging | 1–2 h | Package upgrade test | Reliability and security | Approve dependency upgrade |

**Priority advice:** Do not add new features before P0 is complete. A stable demo with working OCR, a clear AWS story (even local SAM with honest cloud-pending label), honest docs, and verified submission rules is worth more than 3 half-built extra features.

---

## 12. Executive Summary

- **Current technology stack:** Next.js 15 / React 19 / TypeScript / Tailwind / Framer Motion / Recharts / Zustand frontend; FastAPI / Pydantic / SQLite backend; live Open-Meteo weather; Sarvam AI chat + STT + TTS; Ollama fallback available; Pillow + pytesseract package (Tesseract binary missing); AWS SAM template with Lambda/DynamoDB/SNS/EventBridge/API Gateway not deployed; Strands installed but unused.
- **Total features in requested audit list:** 29.
- **VERIFIED WORKING:** 18 (Journey Command Centre, SignalTrust, TransferIQ, ConnectProb, Feasibility Guardian, FogShield, WaitWise, OptionDecay, Last Safe Switch, RecoveryIQ, DecisionTwin, Plan Ladder, Smart Data Request, Resilience Stress Test, AlertBrain, Evidence Ledger, Travel Saathi/YatraSaathi, Benchmark evaluation).
- **PARTIAL:** 8 (JourneyGraph ripple UI, AnnouncementLens actual OCR, Smart Capture, Proactive journey monitoring, Journey Circle, Offline Journey Shield, RescueKit, Multilingual voice assistant).
- **MISSING:** 3 (Change Watch, Regret Analysis, CrowdSignal).
- **Overall completeness:**
  - Strict verified count: **18 / 29 = 62.1%**.
  - If each partial counts as half: **(18 + 4) / 29 = 75.9%**.
  - Basis: feature-by-feature classification above; partials are not counted as complete.
- **AWS integration readiness:** Low for runtime (template + direct handler invocation only; no deploy, no local SAM invoke, frontend bypasses AWS; Amplify missing). Score band ~4/10. Fixing SAM build/local invoke or deploying with a budget alarm is the highest-leverage improvement.
- **AI readiness:** Medium-high for useful grounded Q&A. Real Sarvam chat works in English and Hindi with tool outputs; deterministic fallback works; Strands is not used; Bedrock disabled; tool routing is keyword-based, not LLM function calling; Ollama is reachable but not exercised live.
- **Voice assistant readiness:** Medium. Real Sarvam TTS and STT verified via audio roundtrip; English/Hindi verified; mic capture implemented and previously verified in Chrome but not re-tested; no floating mic, no spoken alerts, no female voice UI, language auto-detect unused by UI.
- **Testing readiness:** Medium. 37/37 pytest pass, typecheck and build pass, all 10 routes return 200, manual curl checks pass for many flows. No E2E test suite; OCR actual execution fails; many endpoints lack pytest coverage; SAM build fails on this host; benchmark is small and self-authored.
- **Hackathon submission readiness:** Almost ready for a product demo, **not yet ready to submit as-is** without fixing P0 items and verifying event rules.
- **Top five remaining blockers:**
  1. Real OCR is broken (Tesseract binary missing) → Smart Capture image demo fails.
  2. AWS is not executing (no cloud deploy, no SAM local invoke; frontend bypasses Lambda/API Gateway).
  3. Missing claimed features (Change Watch, Regret Analysis, CrowdSignal) and docs overstate capabilities.
  4. No LICENSE, no AI-tool disclosure, no student/event-window verification evidence.
  5. Demo fragility (dev server 500 after build; non-functional Date/Travellers inputs; hardcoded benchmark bars could reduce trust).
- **Recommended next five actions in order:**
  1. Install Tesseract, restart backend, re-test OCR on an unseen image.
  2. Decide AWS story: deploy with budget alarm or fix `sam build`/`sam local invoke` and demo locally; keep the frontend honest about which API it calls.
  3. Fix docs, add LICENSE + third-party attribution + AI-tool disclosure, and verify official Winter Hacks rules (deadline, event window, student verification, repo).
  4. Add a clean demo start script and run a full live rehearsal without `next build`.
  5. Do quick P1 wins: share recipient page, removal/wiring of unused home fields, benchmark chart fix, and API/voice/OCR tests.
- **Is the application currently safe to submit?** **No, not yet.** It is safe to demo as a local product prototype after a clean restart, and the core engine/Sarvam integration are real. But submitting now risks credibility on AWS, OCR, missing features, and compliance paperwork. After P0 fixes and honest documentation, it is safe to submit.
- **What would make this project significantly more competitive:**
  - A **live AWS demonstration** (even a small real deploy or a clean SAM local invoke of EventBridge-triggered monitor Lambda writing to DynamoDB and publishing SNS) with the frontend genuinely using the API Gateway endpoint.
  - Working **real OCR** on unseen announcement images, shown live in Smart Capture.
  - A **tight, polished demo** focused on the winter rail story: one journey, one conflict, one OptionDecay chart, one DecisionTwin simulation, one voice question, one recovery approval — with live AWS evidence and proof of the 37 tests.
  - Honest, accurate documentation and a complete compliance pack (license, attribution, AI disclosure, student verification, rules check).
  - One real **Strands/Bedrock or tool-calling** path if the hackathon heavily weights agentic AI, or clear labeling that the agent uses deterministic tool routing with Sarvam/Ollama explanation.

---

### Audit Artifact Notes

- No source code was edited during this audit. The only new file is this report.
- Checks created normal build/test artifacts (`.pytest_cache`, `.next`, `__pycache__`, `tsconfig.tsbuildinfo`, temp `.aws-sam` cleaned). `yatraiq.db` was read and existing records were used; demo state was not reset.
- The frontend dev server was restarted (stale process holding port 3005 was killed) and all 10 routes now return 200. The backend server was not restarted.
