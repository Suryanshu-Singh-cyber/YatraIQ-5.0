# YatraIQ 5.1 — Feature Matrix

Legend: **VERIFIED_LOCAL** = executed and checked on this machine. **VERIFIED_CLOUD** = executed on the public deployment(s). **VERIFIED_LOCAL_AND_CLOUD** = both. **CONFIGURED_ONLY** = code/template exists but not executed. **DEFERRED** = not built.

| Area | Feature | Status | Evidence |
|---|---|---|---|
| Core | Canonical decision engine with bounds, uncertainty, Waitwise action | VERIFIED_LOCAL_AND_CLOUD | 53 backend tests; live `/api/journeys/demo-in-winter-rail` |
| Core | OptionDecay and Last Safe Switch | VERIFIED_LOCAL_AND_CLOUD | Engine + Intelligence page; tests |
| Recovery | RecoveryIQ conditional plans, rejected-option audit, DecisionTwin simulation | VERIFIED_LOCAL_AND_CLOUD | E2E recovery test; production smoke |
| Recovery | RescueKit with constraint tags and official links (RailMadad, IRCTC/139) | VERIFIED_LOCAL_AND_CLOUD | Tests + production smoke |
| New | Regret Analysis (switch now / wait 15 / wait 30 / continue) + wait curve | VERIFIED_LOCAL_AND_CLOUD | Tests + live API keys + Intelligence page |
| New | Change Watch with previous-assessment diff and alert dedup | VERIFIED_LOCAL_AND_CLOUD | `/api/journeys/{id}/watch`; tests; Command page |
| New | JourneyGraph ripple visualization from real engine nodes/edges | VERIFIED_LOCAL_AND_CLOUD | SVG component; E2E; production smoke |
| OCR | Server Tesseract OCR (local runtime) | VERIFIED_LOCAL | Local E2E capture test starts empty and OCR fills fields |
| OCR | Hosted in-browser `tesseract.js` fallback feeding parse + confirmation | VERIFIED_CLOUD | `production-smoke.log`: OCR from empty textarea in 8.8s, extraction, rev 2→3 |
| Voice | Sarvam chat in English/Hindi/Hinglish with grounded tool evidence | VERIFIED_CLOUD | `live-sarvam.log`: `SARVAM:sarvam-105b-conversations`, 4 grounded tools |
| Voice | Sarvam TTS (female speaker `shreya`) | VERIFIED_CLOUD | `live-sarvam.log`: `SARVAM:bulbul:v3`, 274,758 bytes audio |
| Voice | Microphone STT, push-to-talk, barge-in, language select | VERIFIED_LOCAL (earlier); not re-run live in final pass | Code + browser flow; live STT needs microphone permission |
| Agent | Real Strands Agents SDK + OllamaModel executing engine tools | VERIFIED_LOCAL | `strands-agent.log`: `assess_connection_risk` executed, evidence panel |
| Agent | Strands package installed on Render (no Ollama server there) | VERIFIED_CLOUD | Live `/api/ai/status`: `strands_pkg=True`, `strands_active=False` |
| Agent | Deterministic fallback if model unavailable | VERIFIED_LOCAL | Tests |
| PWA | Offline Journey Shield: service worker, snapshot age, reconnect, disabled live actions | VERIFIED_LOCAL | E2E offline test |
| Sharing | Journey Circle random, expiring, revocable `/shared/[token]` page | VERIFIED_LOCAL_AND_CLOUD | E2E; production smoke create/read/revoke |
| Demo | 12-step guided `/demo` with scoped reset | VERIFIED_LOCAL_AND_CLOUD | E2E; production smoke |
| Benchmark | 14 synthetic scenarios, point-ETA baseline vs YatraIQ | VERIFIED_LOCAL | `benchmark_results.json` |
| AWS | SAM template validate + build (Python 3.13) | VERIFIED_LOCAL | `sam-evidence.json`, `sam-local.log` |
| AWS | SAM local invoke: health, risk, monitor | VERIFIED_LOCAL | Invocation IDs in `sam-evidence.json` |
| AWS | SAM local API `/health` and `/assess`; parity with FastAPI | VERIFIED_LOCAL | Identical UNCERTAIN / WAIT_AND_RECHECK |
| AWS | DynamoDB Local persist + read-back | VERIFIED_LOCAL | `dynamodb-local.json`: `PERSISTED_DYNAMODB`, read-back true |
| AWS | Cloud deployment, API Gateway, SNS, EventBridge Scheduler, CloudWatch | CONFIGURED_ONLY | No authorized AWS credentials; not deployed |
| P2 | CrowdSignal | DEFERRED | Not implemented; no fake reports |
| UI | Homepage winter headline + "Launch Winter Rescue Demo" CTA + current date | VERIFIED_LOCAL_AND_CLOUD | E2E + production smoke |
