# YatraIQ 5.1 🧭

### Know when to wait. Know when to switch.

**AI-Powered Travel Intelligence, Uncertainty-Aware Decision Support and Journey Recovery Platform**

Built for **Winter Hacks 2026**

![Python](https://img.shields.io/badge/Python-FastAPI-3776AB)
![Next.js](https://img.shields.io/badge/Next.js-Frontend-black)
![AWS](https://img.shields.io/badge/AWS-SAM%20%7C%20Lambda-orange)
![Sarvam AI](https://img.shields.io/badge/Sarvam-AI%20Voice-purple)
![Testing](https://img.shields.io/badge/Tests-61%20Passed-brightgreen)
![Deployment](https://img.shields.io/badge/Prototype-Live-success)

## 🚀 Try YatraIQ

| Resource | Link |
|---|---|
| Live Application | [Launch YatraIQ](https://yatra-iq-5-0-7i6p-dusky.vercel.app/) |
| Interactive Guided Demo | [Experience YatraIQ](https://yatra-iq-5-0-7i6p-dusky.vercel.app/demo) |
| Backend API | [Render Backend](https://yatraiq-5-0.onrender.com/) |
| API Documentation | [Swagger API](https://yatraiq-5-0.onrender.com/docs) |
| Demo Video | [YouTube Demo](PASTE_YOUTUBE_LINK_HERE) |

---

## 1. The Problem

Imagine travelling from Lucknow to New Delhi through Kanpur during winter.

Dense fog delays your first train. Your next train is scheduled to depart shortly. Different information sources provide conflicting arrival estimates. The station announces a platform change.

You are left with questions:

- Will I make my next connection?
- Should I wait or book an alternative?
- How much more will it cost if I wait another hour?
- When will my cheapest backup become unavailable?
- Which information source should I trust?
- What happens if the weather conditions worsen?

Traditional travel applications primarily help passengers discover routes, check schedules and track transport status.

However, displaying a delay is not the same as helping someone make a decision during a disruption.

**YatraIQ addresses this decision-making gap.**

Our goal is to help passengers make timely, informed and explainable travel decisions when information is incomplete, conflicting or changing.

---

## 2. Our Solution

YatraIQ is an intelligent travel resilience platform that continuously evaluates a journey using available evidence, passenger constraints, connection feasibility, weather conditions and alternative travel options.

Instead of simply reporting that a train is delayed, YatraIQ answers:

> What should I do next, when should I do it, and why?

The platform combines:

- Uncertainty-aware decision intelligence
- Knowledge of multimodal journey connections
- Real-time weather integration
- Optical Character Recognition
- Evidence-based risk assessment
- Interactive journey simulation
- Multilingual conversational AI
- Time-sensitive recovery recommendations
- AWS-compatible serverless architecture

YatraIQ focuses on preventing avoidable journey failures rather than only reporting disruptions after they occur.

---

## 3. What Makes YatraIQ Different?

| Capability | Conventional Travel Tools | YatraIQ |
|---|---|---|
| Journey planning | Route and schedule discovery | Planning with disruption-aware decision support |
| Arrival estimates | Often display a single ETA | Evaluates conflicting estimates using uncertainty bounds |
| Connection risk | Passenger interprets timing | Estimates transfer feasibility and connection slack |
| Backup options | Lists alternative routes | Evaluates conditional recovery options |
| Waiting decisions | Usually left to passenger | Estimates how waiting affects remaining choices and costs |
| Platform changes | Displays updated information when available | Recalculates connection feasibility after confirmation |
| What-if analysis | Often limited | Interactive, isolated journey simulation |
| AI assistance | General travel questions | Journey-aware, multilingual assistance |
| Explainability | Varies by application | Decision reasons and evidence history |
| Offline resilience | Varies by application | Cached journey context with freshness awareness |

This comparison describes YatraIQ's design emphasis relative to typical travel tools. It is not a comprehensive benchmark of every commercial travel platform.

---

## 4. Flagship Innovations

### 4.1 OptionDecay

**Waiting is not always free.**

OptionDecay evaluates how available recovery choices and their estimated cost change as the passenger delays a decision.

In our demonstrated synthetic winter journey:

- Initially available conditional alternatives: 3
- Alternatives remaining after waiting 60 minutes: 1
- Increase in the cheapest remaining estimated fare: ₹4,400

This helps passengers understand the potential financial and operational consequences of waiting.

### 4.2 Last Safe Switch

Identifies the estimated remaining decision window before a preferred recovery option becomes infeasible.

Rather than immediately recommending a switch whenever a delay occurs, YatraIQ evaluates whether there is still time to obtain better information.

### 4.3 DecisionTwin

An interactive digital representation of the current journey.

Passengers can simulate:

- Additional travel delays
- Waiting time
- Longer transfer duration
- Platform changes
- Disruption scenarios

The engine recalculates risk and conditional recovery options without modifying the active journey.

### 4.4 SignalTrust

Transport information may be inconsistent, incomplete or outdated.

SignalTrust evaluates information freshness, disagreement and evidence provenance to construct conservative arrival ranges.

The engine avoids presenting uncertain predictions as guaranteed outcomes.

### 4.5 AnnouncementLens

Passengers can upload an image of a station announcement or transport information board.

The OCR workflow:

1. Extracts information from the uploaded image.
2. Identifies relevant transport details.
3. Presents extracted information for passenger confirmation.
4. Updates the journey evidence.
5. Recalculates the connection risk.

The hosted application uses genuine browser-based Tesseract.js OCR.

### 4.6 YatraSaathi

A multilingual AI travel companion powered by Sarvam AI.

Capabilities include:

- English, Hindi and Hinglish assistance
- Speech-to-text interaction
- Natural speech generation
- Journey-aware conversational responses
- Female voice support
- Grounded travel decision assistance

The decision engine remains the authoritative source for journey assessments. The language model helps communicate the results rather than independently inventing journey decisions.

---

## 5. Complete Feature Ecosystem

| Module | Purpose |
|---|---|
| Command Centre | Centralized journey status and decision intelligence |
| SignalTrust | Conflicting and stale information handling |
| TransferIQ | Passenger-specific transfer time estimation |
| ConnectProb | Connection feasibility assessment |
| Feasibility Guardian | Validates temporal and passenger constraints |
| FogShield | Weather-related disruption assessment |
| WaitWise | Wait, verify or switch guidance |
| OptionDecay | Time-sensitive recovery choice evaluation |
| Last Safe Switch | Remaining decision window estimation |
| RecoveryIQ | Alternative journey ranking |
| DecisionTwin | Interactive what-if simulation |
| AnnouncementLens | Image-based announcement extraction |
| Smart Capture | Review, confirmation and evidence updates |
| Plan Ladder | Structured backup plans |
| JourneyGraph | Downstream journey impact visualization |
| Smart Data Request | Identifies information needed for better decisions |
| Resilience Stress Test | Evaluates disruptive scenarios |
| Regret Analysis | Compares decision trade-offs |
| Change Watch | Tracks relevant journey changes |
| AlertBrain | Alert management and deduplication |
| Evidence Ledger | Traceable decision history |
| Journey Circle | Read-only journey sharing |
| RescueKit | Passenger recovery assistance |
| Offline Shield | Cached journey access |
| YatraSaathi | Multilingual conversational travel assistant |
| Intelligence Lab | Benchmarking and integration diagnostics |

---

## 6. System Architecture

```mermaid
flowchart TB
    A[Passenger / Traveller]

    A --> B[Next.js Web Application]
    B --> C[FastAPI Backend]
    C --> D[Canonical Journey Decision Engine]

    E[Passenger Observations] --> D
    F[Open-Meteo Weather] --> D
    G[AnnouncementLens OCR] --> D

    D --> H[SignalTrust]
    D --> I[TransferIQ and ConnectProb]
    D --> J[OptionDecay and WaitWise]
    D --> K[RecoveryIQ and DecisionTwin]

    H --> L[Explainable Decision]
    I --> L
    J --> L
    K --> L

    L --> M[YatraSaathi - Sarvam AI]
    L --> N[Alerts and Evidence Ledger]
    L --> O[Recovery Plans]

    C --> P[SQLite Storage]

    Q[AWS SAM Local] --> R[AWS Lambda Handlers]
    R --> D
    R --> S[DynamoDB Local]
```

The architecture separates:

- Presentation and user interaction
- Evidence collection
- Deterministic decision intelligence
- AI-powered communication
- Persistence
- Cloud-compatible execution

This separation allows the decision engine to operate consistently across the local API and AWS Lambda execution paths.

---

## 7. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, Tailwind CSS, TypeScript |
| Backend | Python, FastAPI, Pydantic |
| Decision Intelligence | Deterministic algorithms, uncertainty intervals, constraint-based ranking |
| Conversational AI | Sarvam AI |
| Speech Recognition | Sarvam Saaras v4 |
| Text-to-Speech | Sarvam Bulbul v3 |
| Local Agent Framework | AWS Strands Agents |
| Local Language Model | Ollama, Llama 3.2 3B |
| Computer Vision / OCR | Tesseract, Tesseract.js |
| Weather Intelligence | Open-Meteo |
| Database | SQLite, DynamoDB adapter |
| Serverless Development | AWS SAM, AWS Lambda, API Gateway |
| Infrastructure Configuration | AWS CloudFormation / SAM |
| Testing | Pytest, Playwright, TypeScript type checking |
| Deployment | Vercel, Render |
| Offline Functionality | Service Worker and local caching |

---

## 8. AWS Integration

AWS is an integral part of YatraIQ's serverless development architecture.

The project implements AWS-compatible handlers, infrastructure templates and local execution workflows to support future managed cloud deployment.

### AWS Architecture

```mermaid
flowchart LR
    A[Client Application] --> B[API Gateway]
    B --> C[AWS Lambda]
    C --> D[Journey Decision Engine]
    D --> E[DynamoDB]

    F[EventBridge Scheduler] -.-> G[Monitoring Lambda]
    G -.-> H[SNS Notifications]
    C -.-> I[CloudWatch]
    G -.-> I
```

Solid connections represent the locally validated execution path and persistence integration. Dotted connections represent configured or proposed managed cloud integrations that have not been deployed and verified.

### AWS Execution Evidence

| AWS Technology | Implementation | Verification |
|---|---|---|
| AWS SAM | Infrastructure validation and build | Verified locally |
| AWS Lambda | Health, risk assessment and monitor handlers | Verified locally |
| API Gateway | Local HTTP API execution | Verified through SAM |
| Amazon DynamoDB | Persistence adapter | DynamoDB Local read/write verified |
| AWS Strands Agents | Agent tool execution | Verified locally with Ollama |
| EventBridge Scheduler | Scheduled monitoring configuration | Configured only |
| Amazon SNS | Alert publication integration | Configured only |
| CloudWatch | Logging configuration | Cloud execution not verified |

### Verified Results

- `sam validate` passed.
- `sam build` passed.
- `sam local invoke` returned successful responses.
- `sam local start-api` served working endpoints.
- DynamoDB Local persistence and read-back succeeded.
- SAM and FastAPI produced matching journey assessment results.
- Strands Agents executed a connection-risk assessment tool locally.

### Deployment Transparency

The publicly accessible prototype is hosted on Vercel and Render.

The AWS serverless architecture has been executed and tested locally using AWS SAM and Docker. A managed AWS cloud deployment was not completed because authorized AWS credentials were unavailable during development.

We intentionally distinguish actual AWS execution evidence from configured cloud infrastructure.

---

## 9. Explainable AI and Responsible Decision Intelligence

Travel decisions have real consequences.

YatraIQ follows several design principles:

- Do not present uncertain estimates as guaranteed predictions.
- Preserve evidence sources and freshness.
- Separate language generation from decision calculation.
- Require passenger confirmation before applying extracted observations.
- Evaluate alternatives against stated constraints.
- Avoid treating simulated booking availability as confirmed inventory.
- Maintain traceable decision history.
- Distinguish live, cached, estimated and simulated information.

The platform provides decision support. It does not automatically purchase tickets, guarantee connections or replace official transport information.

---

## 10. Testing and Benchmark Results

The final development report records the following verification results:

| Verification | Result |
|---|---|
| Backend automated tests | 53 passed |
| Playwright end-to-end tests | 8 passed |
| Combined test suite | 61 passed |
| Frontend type checking | Passed |
| Production build | Passed |
| Hosted OCR extraction | Verified |
| Hosted Sarvam AI chat and TTS | Verified |
| AWS SAM local execution | Verified |
| DynamoDB Local persistence | Verified |
| Local Strands tool execution | Verified |

### Synthetic Decision Benchmark

YatraIQ was evaluated on 14 synthetic journey-disruption scenarios against a point-ETA decision baseline.

| Metric | Reported Result |
|---|---:|
| Baseline invalid recommendation rate | 71.4% |
| YatraIQ invalid recommendation rate | 0% |
| Explicitly uncertain scenarios | 35.7% |
| Decision-window accuracy | 85.7% |
| Average decision latency | 6.96 ms |

These results demonstrate the behaviour of the decision policy in controlled synthetic scenarios.

They do not establish real-world railway prediction accuracy, production-scale latency or guaranteed passenger outcomes.

The objective is not to eliminate uncertainty artificially, but to make uncertainty visible and actionable.

---

## 11. Impact and Use Cases

### Everyday Passengers

Understand whether to wait, verify information or evaluate alternatives during a disrupted journey.

### Students and Working Professionals

Assess time-sensitive travel decisions involving examinations, interviews, meetings or important commitments.

### Families and Senior Citizens

Access simplified recovery information and share read-only journey context with trusted contacts.

### Multilingual Travellers

Interact with travel intelligence through natural-language conversations and supported speech features.

### Transport and Mobility Platforms

Explore an embeddable decision-support layer that complements existing tracking and booking systems.

---

## 12. Scalability and Future Roadmap

Future development priorities include:

- Integration with authorized railway and aviation data providers
- Real-time transport availability and schedule APIs
- Managed AWS deployment
- Cloud-based proactive monitoring
- Persistent cloud storage
- Crowdsourced disruption observations
- Wider multilingual accessibility
- Integration with transport operators
- Real-world validation and larger benchmark datasets
- Mobile application development

The existing architecture provides a foundation for these extensions without requiring the core decision engine to be rewritten.

---

## 13. Learning and Growth

Building YatraIQ provided practical experience across:

- Designing uncertainty-aware decision algorithms
- Developing modular Python services
- Implementing AI agent tool execution
- Integrating multilingual speech and conversational AI
- Deploying a full-stack web application
- Developing and testing AWS serverless infrastructure
- Building OCR-driven evidence workflows
- Implementing automated testing and end-to-end verification
- Communicating AI limitations and responsible product design

One of the most important lessons was that intelligence is not simply producing an answer. It is understanding when the available evidence is insufficient to make a confident decision.

---

## 14. Developer

**Suryanshu Singh**

Developed for Winter Hacks 2026.

GitHub: [Suryanshu-Singh-cyber](https://github.com/Suryanshu-Singh-cyber)

---

## Our Vision

A delayed train should not ruin an entire journey.

YatraIQ aims to transform travel disruption management from reactive information tracking into proactive, accessible and explainable decision support.

### Every journey. Every connection. One intelligent travel companion.

**YatraIQ: Know when to wait. Know when to switch.**
