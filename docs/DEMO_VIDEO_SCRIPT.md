# YatraIQ 5.0 — 2:45 Demo Video Script

Target length: 2 minutes 45 seconds. One scenario: winter rail disruption at Kanpur Central.

## 0:00–0:15 — Hook

**Screen:** Home page.

**Voice:** "Winter fog can make a train late. A single ETA cannot tell you whether to wait or switch. YatraIQ 5.0 answers that question."

## 0:15–0:35 — Launch winter rail demo

**Action:** Click **Launch Winter Rail Demo**. Open **Command Centre**.

**Voice:** "This is a synthetic winter rail journey from Lucknow to Delhi with a tight connection at Kanpur. Train 12419 is delayed by fog."

## 0:35–0:55 — Uncertainty-aware connection

**Action:** Point to connection status and slack bounds.

**Voice:** "Two sources disagree on arrival time. YatraIQ does not fake a single ETA. It shows worst slack minus 20 minutes and best slack plus 8 minutes, so the connection is marked UNCERTAIN."

## 0:55–1:15 — OptionDecay and WaitWise

**Action:** Open **Recovery** or scroll to OptionDecay. Run a 60-minute wait simulation.

**Voice:** "OptionDecay shows what waiting costs. After 60 minutes, only one backup remains and the cheapest option jumps by 4,400 rupees. WaitWise recommends wait and recheck now, not an unsafe switch."

## 1:15–1:40 — AnnouncementLens OCR

**Action:** Open **Smart Capture**. Upload the train board image or load the sample board. Click **Extract Structured Fields**. Show service 12419, CNB, PF 9, delay 35 minutes, ETA 07:50. Click **Confirm & Recalculate Active Journey**.

**Voice:** "The traveller photographs the station board. Real Tesseract OCR extracts the fields. Nothing changes until the user confirms. On confirm, the journey revision increases and risk is recalculated."

## 1:40–2:05 — Multilingual voice assistant

**Action:** Click the floating microphone button or open **Ask AI**. Show the mic, language selector, female voice option, and a Hindi or Hinglish question. Let YatraSaathi answer with Sarvam STT, chat, and TTS.

**Voice:** "YatraSaathi uses Sarvam AI for speech-to-text, chat, and text-to-speech. Ask in English, Hindi, or Hinglish. If the API is unavailable, the grounded fallback still answers."

## 2:05–2:25 — Genuine AWS execution

**Action:** Show terminal output from `docs/evidence/sam-local.log` and the SAM local API call.

**Voice:** "The same decision engine runs in AWS Lambda with Python 3.13. Here is real local SAM execution for health, risk assessment, and scheduled monitoring. Cloud resources are defined in the SAM template and truthfully marked as local, not cloud deployed."

## 2:25–2:45 — Close and limitations

**Action:** Show **Intel Lab**, tests, and build results. Then show limitations and licence.

**Voice:** "Tests pass, the frontend builds, and the app marks simulated and estimated data honestly. YatraIQ 5.0 does not book tickets or pretend to be a live carrier. It helps a traveller make a safer decision when a winter journey goes wrong."

**On-screen text:** MIT License. Built with Devin, ChatGPT, Antigravity, and FreeBuff. Synthetic demo data.

## Recording notes

- Record in 1080p, landscape, with clear cursor highlights.
- Show real terminal output, not edited numbers.
- Do not claim AWS cloud deployment; say "local SAM execution".
- Upload to YouTube (unlisted or public) or Vimeo and add the URL to the submission form.
