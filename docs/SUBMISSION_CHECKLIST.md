# YatraIQ 5.1 — Submission Checklist

## Automated checks (verified on 2026-12-19)

- [x] Backend pytest: 53 passed, 1 warning
- [x] Frontend TypeScript typecheck (`npm run typecheck`)
- [x] Frontend production build (`npm run build`, 14 routes)
- [x] Playwright E2E: 8 passed against local production build
- [x] Combined `python -m pytest -q`: 61 passed (backend + E2E with local servers running)
- [x] SAM validate (template valid, python3.13)
- [x] SAM build
- [x] SAM local invoke: health, risk, monitor (all 200)
- [x] SAM local start-api: `/health` 200, `/assess` 200 UNCERTAIN / WAIT_AND_RECHECK
- [x] FastAPI vs SAM Lambda parity: identical results
- [x] DynamoDB Local round-trip: `PERSISTED_DYNAMODB`, read-back true
- [x] Benchmark regenerated: 14 scenarios, see `benchmark_results.json`
- [x] Strands tool execution trace saved (`docs/evidence/strands-agent.log`)
- [x] Secret scan of tracked files: no tokens found

## Public deployment (commit c2b825c)

- [x] Render backend live and serving commit `c2b825cf`: `https://yatraiq-5-0.onrender.com`
- [x] Vercel frontend live on commit `c2b825c`: `https://yatra-iq-5-0-7i6p-dusky.vercel.app`
- [x] `/api/health`, `/api/ocr/status`, `/api/ai/status` OK
- [x] CORS allows the Vercel origin
- [x] Public demo guard: non-demo journey returns 403
- [x] Live hosted OCR from an empty textarea (browser `tesseract.js`) and confirmation recalculates revision
- [x] Live Sarvam chat + TTS verified
- [x] Live assistant evidence panel, ripple graph, RescueKit, shared page verified
- [x] Render build installs `requirements-agent.txt` (`strands_pkg=True`, agent inactive without Ollama)

## Not done / configured only

- [ ] AWS cloud deployment (no authorized AWS credentials; not claimed)
- [ ] CrowdSignal (deferred, not faked)
- [ ] Demo video recorded, uploaded, and URL submitted — **manual**
- [ ] Final hackathon form submitted — **manual**
- [ ] Official rules, deadline (Dec 20 midnight IST), eligibility, and team verification — **manual**
- [ ] Optional live microphone STT re-check on hosted HTTPS — **manual** (needs mic permission)
- [ ] Remove temporary hosted test data? Demo reset restores synthetic demo journeys; hosted DB is temporary in any case.

## Submission assets

- GitHub: `https://github.com/Suryanshu-Singh-cyber/YatraIQ-5.0`
- Frontend: `https://yatra-iq-5-0-7i6p-dusky.vercel.app`
- Backend: `https://yatraiq-5-0.onrender.com`
- Guided demo: `https://yatra-iq-5-0-7i6p-dusky.vercel.app/demo`
- Write-up: `docs/SUBMISSION.md`
- Video script: `docs/DEMO_VIDEO_SCRIPT.md`
- Readiness report: `docs/FINAL_WINNING_READINESS_REPORT.md`
- Evidence: `docs/evidence/`, `benchmark_results.json`, `test_results.json`
