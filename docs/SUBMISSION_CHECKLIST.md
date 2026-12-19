# Submission Checklist — YatraIQ 5.0

## Product

- [x] Backend health verified (`GET /api/health` -> 200)
- [x] 40 pytest tests pass (`python -m pytest -q`)
- [x] Frontend typecheck passes (`npm run typecheck`)
- [x] Frontend production build passes (`npm run build`, 13 static routes)
- [x] All 10 frontend routes return 200 locally
- [x] Tesseract OCR verified on train and flight sample images
- [x] OCR confirmation increases revision and recalculates the journey
- [x] Sarvam chat, STT, and TTS verified live
- [x] Female voice `shreya` verified with `bulbul:v3`
- [x] Automatic language detection added from STT language code
- [x] Global microphone button added
- [x] Home date and travellers fields wired to API and total fare estimate
- [x] Hardcoded benchmark bars removed
- [x] One-click `START.bat` added and waits for health before opening browser

## AWS

- [x] SAM runtime updated from Python 3.12 to Python 3.13
- [x] `sam build` passed
- [x] `sam local invoke` passed for health, risk, and monitor
- [x] `sam local start-api` passed for `GET /health` and `POST /assess`
- [x] Real SAM logs saved in `docs/evidence/sam-local.log`
- [x] `POST /assess` connected to canonical journey risk calculation
- [ ] AWS cloud deployment — blocked: no AWS credentials; not claimed

## Security and repository

- [x] `.env`, database, keys, credentials excluded from git
- [x] No secret patterns found in tracked files
- [x] No `.env` or database files in git history
- [x] Restricted CORS (removed wildcard `*`)
- [x] Public demo mode restricts changes to `demo-*` journeys
- [x] Public demo mode rate-limits AI/voice calls per IP
- [x] Sarvam key stays server-side
- [x] MIT LICENSE and third-party attribution added
- [x] AI-tool disclosure added (Devin, ChatGPT, Antigravity, FreeBuff)
- [x] README updated with setup, tests, AWS, deployment, limitations
- [x] Submission write-up prepared
- [x] 2:45 demo video script prepared

## Public hosting

- [x] Public GitHub repository: `https://github.com/Suryanshu-Singh-cyber/YatraIQ-5.0`
- [x] Vercel duplicate path fix pushed on `main` (commit `7fc3543`): root `vercel.json` removed, `apps/web/vercel.json` added
- [x] Render backend deployed: `https://yatraiq-5-0.onrender.com`
- [x] Render `GET /api/health` returns 200
- [x] Render `GET /api/ocr/status` returns 200
- [ ] Deploy frontend on Vercel from the dashboard (Root Directory `apps/web`, Install `npm install`, Build `npm run build`, env `BACKEND_URL=https://yatraiq-5-0.onrender.com`)
- [ ] Set Render env `CORS_ORIGINS=<Vercel production URL>` after frontend deploy
- [ ] Test deployed frontend URL from a separate browser session

## Needs user action before final submission

- [ ] Deploy frontend on Vercel from the dashboard
- [ ] Set Render env `CORS_ORIGINS` to the Vercel URL
- [ ] Record 2:45 video using `docs/DEMO_VIDEO_SCRIPT.md`
- [ ] Upload video and paste public URLs into the submission form
- [ ] Add Vercel app URL and video URL to README/submission

## Final submission fields

- **Deployed backend URL:** `https://yatraiq-5-0.onrender.com` (verified)
- **Deployed app URL:** pending Vercel dashboard deploy
- **Public GitHub URL:** `https://github.com/Suryanshu-Singh-cyber/YatraIQ-5.0`
- **Video URL:** pending recording
- **AI disclosure:** Devin, ChatGPT, Antigravity, FreeBuff
- **AWS claim:** local AWS SAM verified; cloud not deployed
