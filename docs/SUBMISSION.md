# YatraIQ 5.1 — Submission Write-Up

## One-line pitch

YatraIQ 5.1 tells a winter traveller what to do now, how certain that advice is, and what they lose if they wait.

## Problem

Winter fog and snow cause delays, platform changes, and missed connections. Existing travel apps show a ticket or a single ETA. They do not show uncertainty, option decay, or a safe recovery plan.

## Solution

YatraIQ 5.1 combines:

1. **Truthful risk assessment** — bounds instead of a fake single ETA.
2. **OptionDecay + Regret Analysis** — remaining recovery options and cost jumps if the traveller waits 15 or 30 minutes.
3. **Recovery planning** — conditional alternatives with last-safe-switch timing and rejected-option audit reasons.
4. **AnnouncementLens OCR** — server Tesseract OCR when installed; on hosted runtimes a genuine in-browser `tesseract.js` fallback. Text is parsed, reviewed by the passenger, confirmed, and only then recalculated.
5. **YatraSaathi voice assistant** — Sarvam AI chat, STT, and TTS in English, Hindi, and Hinglish; real Strands Agents SDK execution with local Ollama tools when available; deterministic fallback always present. An agent evidence panel shows mode, model, tools executed, data freshness, and elapsed time.
6. **Change Watch** — compares each evaluation with the previous stored assessment and explains what changed, why it matters, what to verify, and estimated decision time. Alerts are deduplicated.
7. **Journey Circle** — expiring, revocable, read-only `/shared/[token]` page with arrival range, last update, and passenger-approved update.
8. **Offline Journey Shield** — service worker shell cache, saved snapshot with timestamp, OFFLINE/CACHED banner, reconnect retry, disabled live actions.
9. **RescueKit** — constraint-aware passenger assistance with official links (RailMadad, IRCTC / 139) and clear disclaimers.
10. **JourneyGraph ripple visualization** — real nodes and edges from the engine.
11. **Genuine AWS integration** — AWS SAM template and Python 3.13 Lambda handlers sharing the same canonical decision engine. Local Lambda invoke, local API, and local DynamoDB round-trip are verified; evidence is in `docs/evidence/`.

## Winter railway scenario

Train 12419 (Gomti Express) arrives at Kanpur Central late because of dense winter fog. The traveller has a connecting train to Delhi. Two sources disagree on arrival time, so the engine reports `UNCERTAIN` with worst slack `-20` minutes and best slack `+8` minutes. It advises `WAIT_AND_RECHECK` and shows the cost jump if the traveller waits.

## Verified evidence (see docs/FINAL_WINNING_READINESS_REPORT.md)

- Backend pytest: 53 passed (40 original + 13 new for Regret, Change Watch, RescueKit, share links, OCR status, Strands status, benchmark, SAM parity).
- Frontend: TypeScript typecheck passed; production build passed with 14 routes.
- Playwright E2E: 8 assertion-based tests passed (home, guided demo + conflict, OCR review + confirm, recovery simulation + approval, shared link + revoke, assistant evidence panel, mobile overflow, offline cached snapshot).
- OCR: real Tesseract verified locally on train and flight sample images; hosted runtimes use in-browser `tesseract.js` because Render's native Python runtime has no Tesseract binary.
- Strands: real `strands-agents` 1.70 SDK with `OllamaModel` executed engine tools locally; trace saved in `docs/evidence/strands-agent.log`.
- Voice: Sarvam chat used `sarvam-105b-conversations`; TTS used `bulbul:v3`; female speaker `shreya` returned WAV audio; hosted backend now has `SARVAM_API_KEY` configured server-side.
- Benchmark: 14 synthetic scenarios comparing point-ETA baseline with YatraIQ; results include invalid recommendation rate, uncertain rate, missed viable opportunities, decision-window accuracy, latency, and duplicate alerts. Synthetic only.

## Honest limitations

- AWS cloud deployment was not done because authorized AWS credentials were unavailable. Local AWS SAM execution and DynamoDB Local are real and logged. No cloud services are claimed.
- Public GitHub repository: `https://github.com/Suryanshu-Singh-cyber/YatraIQ-5.0`.
- Live backend: `https://yatraiq-5-0.onrender.com`.
- Live frontend: `https://yatra-iq-5-0-7i6p-dusky.vercel.app`.
- Free hosting limitations: temporary `/tmp` SQLite database, cold starts, and per-IP AI/voice rate limits.
- Fares, schedules, and benchmark scenarios are estimates or synthetic data.
- CrowdSignal is deferred and not implemented.
- Hosted Render has no local Ollama model, so Strands executes only on local/Ollama runtimes. Hosted assistant uses Sarvam AI.
- Hindi OCR quality depends on the OCR engine and source image; not guaranteed.

## AI-tool disclosure

Built with help from Devin, ChatGPT, Antigravity, and FreeBuff. All output was tested and adapted by the team.
