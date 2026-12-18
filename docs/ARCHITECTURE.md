# YatraIQ 5.0 Architecture

```mermaid
flowchart TD
    UI["Next.js Web App (10 Responsive Screens)"] --> API["FastAPI Backend (:5050)"]
    API --> ENG["Canonical Decision Engine (backend/domain/engine.py)"]
    API --> DB["SQLite Local Persistence"]
    API --> WX["Open-Meteo Live Weather (FogCast)"]
    API --> OCR["AnnouncementLens 2.0 (Pillow + Tesseract / Fallback)"]
    API --> AI["YatraSaathi Agentic AI (17 Allowlisted Tools + Ollama / Fallback)"]
    AI --> ENG
    EVT["Amazon EventBridge Scheduler"] --> LMB["AWS Lambda Handlers (backend/handlers/aws_lambda.py)"]
    LMB --> ENG
    LMB --> DDB["Amazon DynamoDB"]
    LMB --> SNS["Amazon SNS Material Alerts"]
    LMB --> CW["Amazon CloudWatch Structured Logs"]
```

## Single Canonical Decision Engine
Every consumer — the REST API, DecisionTwin what-if simulator, AWS Lambda handlers, YatraSaathi AI assistant, and the deterministic benchmark runner — executes `backend/domain/engine.py` directly. There is zero duplicated decision logic.

## Data-Mode Separation
Each record carries a `DataMode` enum (`LIVE`, `CACHED`, `PASSENGER_OBSERVED`, `USER_ENTERED`, `ESTIMATED`, `SIMULATED`) so synthetic demo transport schedules are never confused with live weather or passenger-confirmed announcements.
