# YatraIQ 5.0 Feature Inventory

## Core Decision Engines (`backend/domain/engine.py`)
1. **FogCast** — Real Open-Meteo weather exposure scoring (independent from confirmed delays).
2. **SignalTrust** — Conservative arrival envelope; handles conflicts, stale data, missing sources, duplicates, reordered updates, and station/service mismatches.
3. **AnnouncementLens 2.0** — Pillow + optional Tesseract OCR, regex structured extraction, irrelevant rejection, and explicit user confirmation gate.
4. **TransferIQ** — Mode-, hub-, platform/gate-, luggage-, family-, mobility-, security-, baggage-, and immigration-aware transfer bounds.
5. **ConnectProb** — Bounded best/worst slack feasibility (`FEASIBLE_UNDER_STATED_BOUNDS`, `UNCERTAIN`, `INFEASIBLE`, `UNKNOWN`) plus explicitly labeled synthetic scenario grid.
6. **Last Safe Switch** — Distinguishes provider booking cutoffs from physical reachability deadlines.
7. **OptionDecay** — Re-evaluates feasibility at `+0, +5, +10, +15, +20, +30, +60` min to expose expiring backups and waiting cost jumps.
8. **WaitWise** — Single clear next action with reasons and flip conditions.
9. **RecoveryFeasibility Guardian** — Independent checks across reachability, operational status, booking availability, accessibility, budget, and hard deadlines.
10. **RecoveryIQ** — Transparent constrained ranking (`balanced`, `fastest`, `cheapest`, `fewest_transfers`) plus rejected audit trail.
11. **DeadlineIQ** — Hard vs soft downstream commitment impact.
12. **DecisionTwin** — Isolated what-if simulations without mutating active state.
13. **JourneyGraph & RippleSim** — Downstream commitment dependency propagation.
14. **Adaptive Plan Ladder** — Plans A, B, C, and D with checklists.
15. **FogShield** — Correlated weather corridor exposure matrix across improving/persistent/worsening scenarios.
16. **Smart Data Request** — Minimum missing facts that could flip the recommendation.
17. **AlertBrain** — Deduplicated, revision-based material alerts.
18. **Decision Evidence Ledger** — Revision history and stale-approval rejection (`HTTP 409`).
19. **Resilience Stress Test** — Pre-departure 6-case disruption evaluation.

## Frontend Screens (10 Connected App Router Pages)
- `/` Explorer & Landing
- `/command` Journey Command Centre
- `/intelligence` Decision Intelligence (OptionDecay charts, SignalTrust, Plan Ladder, FogShield)
- `/recovery` Recovery & DecisionTwin
- `/capture` Smart Capture (OCR + Sample Boards)
- `/planner` AI Trip Architect
- `/explore` Global Tourism Explorer (11 curated destinations across 10 countries)
- `/assistant` YatraSaathi AI (Web Speech API Voice + 17 tools)
- `/trips` My Trips, Profile, Offline Shield & Journey Circle share token
- `/lab` Intelligence Lab (Real test & benchmark results, AWS/LLM/OCR status)
