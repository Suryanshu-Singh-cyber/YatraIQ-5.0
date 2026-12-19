# YatraIQ 5.1 — Limitations and Honest Disclaimers

## Data and accuracy

- No live railway feed or ticket inventory is connected. Schedules in demos are `SIMULATED`.
- Passenger-uploaded or typed announcements are `PASSENGER_OBSERVED` and are never presented as verified official data.
- Fares, transfer durations, and buffer assumptions are `ESTIMATED`.
- Weather comes from Open-Meteo when online; cached data is labelled with its timestamp.
- Benchmark results are synthetic, self-authored scenarios on one journey. They do not measure real-world prediction accuracy. The point-ETA baseline is a simple strawman.

## OCR

- Hosted Render has no Tesseract binary. The public site runs genuine in-browser OCR with `tesseract.js` loaded from jsDelivr. It needs internet access to the CDN.
- Recognition of Hindi text depends on image quality and engine availability. The app tries `eng+hin` and falls back to `eng`.
- OCR text is untrusted until the passenger reviews and confirms it. No journey field is overwritten without confirmation.

## Voice and agent

- Sarvam chat and TTS are live on Render (server-side key; never sent to the browser).
- Microphone STT needs browser permission and HTTPS; the text fallback always works.
- Strands Agents SDK executes real engine tools only where an Ollama server is reachable (local development). On Render the package is installed but the agent is inactive; Sarvam AI and the deterministic engine serve replies there.
- The local `llama3.2:3b` model sometimes phrases the final advice imprecisely even when grounded in tool output. Tool evidence is shown to the user.

## AWS

- AWS cloud deployment was not performed because authorized AWS credentials were not available.
- Local SAM invocation, local API, and DynamoDB Local round-trips are real and logged.
- API Gateway, SNS, EventBridge Scheduler, and CloudWatch are defined in the SAM template only (`CONFIGURED_ONLY`). No cloud resources are claimed.

## Hosting

- Render free tier uses a temporary `/tmp` SQLite database. Stored journeys, observations, and share links can disappear on restart or redeploy. Do not treat hosted storage as permanent.
- Render cold starts can add delay to the first API request.
- Public AI and voice endpoints are rate-limited per IP; this is basic abuse control, not enterprise-grade protection.

## Security

- Share links use random tokens, expiry, and revocation. They show only approved, minimal journey status.
- The public demo restricts mutations to demo journeys; other journey IDs return 403.
- No independent penetration test was done.

## Deferred

- CrowdSignal is not implemented. No crowd reports or live crowd density are fabricated.
- Automatic scheduled monitoring runs only where a scheduler is deployed (AWS EventBridge template) or triggered by the local script; hosted recalculation is user-triggered or via the watch endpoint.
- Demo video recording and upload are manual steps still required.
