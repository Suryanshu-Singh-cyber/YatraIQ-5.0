# Known Limitations & Deferred Items

- **Transport Feeds**: Core demo journeys use explicitly labeled deterministic `SIMULATED` schedules; no restricted railway/airline sites are scraped. Attach authorized APIs via `backend/adapters/transport.py`.
- **Tesseract Binary**: `pytesseract` Python package is installed, but the native `tesseract.exe` binary is not present on this machine's PATH. Image upload preview and structured field extraction work via typed fallback; installing Tesseract enables automatic image-to-text OCR.
- **Ollama Daemon**: Ollama CLI is installed, but the local server (`127.0.0.1:11434`) was not reachable during automated build verification. YatraSaathi automatically uses its grounded deterministic multilingual fallback until Ollama is started with a pulled model (e.g. `ollama pull llama3.2:3b`).
- **Strands Agents**: `strands-agents` package is installed in Python, but YatraIQ uses a direct Ollama + 17-allowlisted-tool orchestrator for reliable local execution.
- **AWS Cloud Deployment**: SAM template and Lambda handlers are configured and locally tested via pytest; cloud deployment to DynamoDB/SNS/EventBridge requires authorized AWS credentials and explicit cost approval.
- **Interactive Map**: Uses an animated SVG multimodal corridor visualizer (`RouteVisualizer`) rather than Leaflet tile calls so the app stays zero-dependency and works cleanly offline.
- **Voice Recognition**: Browser Web Speech API support varies by browser (best in Chromium/Edge) and may require internet connectivity.
- **Production Auth**: Local prototype uses isolated SQLite demo storage without user login/OAuth.
