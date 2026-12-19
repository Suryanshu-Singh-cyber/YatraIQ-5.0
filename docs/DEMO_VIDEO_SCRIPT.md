# YatraIQ 5.1 — 2:45 Demo Video Script

Target length: 2 minutes 45 seconds. One scenario: winter rail disruption at Kanpur Central.
Before recording: run `START_DEMO.bat` (or start backend on 5050 and `npm run dev` on 3005).

## 0:00–0:15 — Hook

**Screen:** Home page.
**Voice:** "A delayed train should not ruin your entire journey. Winter fog makes trains late, but a single ETA cannot tell you whether to wait or switch. YatraIQ 5.1 answers that question."

## 0:15–0:35 — Guided demo

**Action:** Click **Launch Winter Rescue Demo** to open `/demo`. Click **Load Demo Journey** (Step 1). Click step 2 and **Inject Conflict & Recalculate**.
**Voice:** "This is a synthetic winter rail journey — Lucknow to Kanpur to New Delhi. I inject a conflicting 34-minute delay and a platform change. The engine recalculates immediately."

## 0:35–0:55 — Uncertainty and Change Watch

**Action:** Open **Command Centre** (step 6 snapshot or nav). Show connection status, slack bounds, Change Watch card, and JourneyGraph nodes/edges.
**Voice:** "YatraIQ does not fake a single ETA. It shows worst and best slack, marks the connection UNCERTAIN, and Change Watch explains what changed, why it matters, and what to verify. The ripple graph draws real downstream commitments."

## 0:55–1:15 — OptionDecay and Regret Analysis

**Action:** Open **Decision IQ**. Show OptionDecay charts, Regret Analysis cards (Switch now / Wait 15 / Wait 30 / Continue), and waiting curve.
**Voice:** "OptionDecay shows what waiting costs. Regret Analysis compares switching now with waiting 15 or 30 minutes. These are counterfactual engine estimates, not observed outcomes."

## 1:15–1:40 — AnnouncementLens OCR

**Action:** Open **Smart Capture**. Upload `fixtures/sample_train_announcement.png`. Show OCR text and extracted fields (service 12419, CNB, PF 9, delay 35, ETA 07:50). Click **Confirm & Recalculate Active Journey**. Show the toast and updated status.
**Voice:** "The traveller photographs a station board. Server Tesseract runs when available; on hosted runtimes the app runs genuine in-browser tesseract.js OCR. Nothing changes until the passenger confirms. On confirm, the journey revision increments and risk is recalculated."

## 1:40–2:05 — Recovery, voice, and grounded agent

**Action:** Open **Recovery**, run DecisionTwin simulation, show RescueKit with official links. Then open **Ask AI** and ask in Hindi/Hinglish: "क्या मेरी अगली ट्रेन छूट जाएगी?" Click the **Agent evidence panel** to show mode, model, tools, and freshness.
**Voice:** "RecoveryIQ ranks only options that pass reachability, budget, accessibility, and deadline checks. YatraSaathi uses Sarvam voice and grounded engine tools; locally it runs the real Strands Agents SDK with Ollama. Every answer shows its evidence panel."

## 2:05–2:25 — Genuine AWS execution

**Action:** Open **Intel Lab** (step 12). Show AWS Integration Status card, benchmark chart, and then terminal output from `docs/evidence/sam-local.log` / `sam-evidence.json`.
**Voice:** "The same decision engine runs in AWS Lambda with Python 3.13. Here is real local SAM execution for health, risk, and monitoring, plus a local DynamoDB round-trip and a parity check with FastAPI. Cloud resources are defined and truthfully marked as not cloud deployed."

## 2:25–2:45 — Close and limitations

**Action:** Show **Journey Circle** shared page from My Trips, then tests summary and licence.
**Voice:** "The passenger can share a read-only, expiring, revocable status link with family. Tests, typecheck, build, and Playwright E2E pass. YatraIQ marks simulated and estimated data honestly. It does not book tickets or claim cloud deployment. It helps a traveller make a safer decision."

**On-screen text:** MIT License. Built with Devin, ChatGPT, Antigravity, and FreeBuff. Synthetic demo data.

## Recording notes

- Record in 1080p landscape with clear cursor highlights.
- Show real terminal output, not edited numbers.
- Do not claim AWS cloud deployment; say "local SAM execution".
- Backup workflow if internet fails: local backend and frontend still work; in-browser OCR needs internet for the tesseract.js CDN — use server Tesseract locally (`TESSERACT_CMD` in `.env`).
- Reset with **Reset demo** (only affects synthetic demo journeys).
- Upload to YouTube (unlisted or public) or Vimeo and add the URL to the submission form.
