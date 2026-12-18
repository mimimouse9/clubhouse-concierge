# Clubhouse Concierge

**Clubhouse Concierge** is a multi-agent travel golf planner built with **Google Agent Development Kit (ADK-Python)**, **Vertex AI**, **FastAPI**, and a **React + Vite** minimalist dashboard.

### Problem & Solution
Planning an away round of golf normally means juggling five separate websites: course specs and facilities (is there a halfway house with a bathroom?), weather forecasts to pack the right layers, green-fee sheets and booking links, notable course history/trivia, and hotel driving logistics.

**Clubhouse Concierge** dispatches five specialized ADK sub-agents in parallel to compile a single, calm, cited **Course Dossier** using **strictly publicly available data (zero synthetic/fabricated runtime data)** — paired with a context-aware concierge chat, human-in-the-loop (HITL) tee-time calendar holds (`.ics`), saved-course comparison, and a live observability trace drawer.

---

## Key Features
- **Course & Facilities Dossier** — Holes, par, slope/course rating, difficulty, expected round time, dress code, and a verified checklist (halfway house, restrooms, parking, equipment rentals, pro shop, practice range, dining).
- **Weather & Attire Guide** — Live forecast from **Open-Meteo** (no API key) with morning/midday/afternoon windows, rain/wind/UV metrics, and tailored outfit & bag checklists. Dates beyond 15 days are honestly flagged as outside the forecast window.
- **Booking Options & Published Fees** — Live Google Search grounding for official & third-party booking links, published green-fee tiers, booking windows, and handicap requirements. **Never fabricates live tee-time slot counts.**
- **Confirm-First Tee-Time Holds (HITL)** — Native ADK `FunctionTool(..., require_confirmation=True)` pauses execution for explicit approval before saving a tentative calendar hold and generating a downloadable `.ics` invite (no payment charged).
- **Stories, History & Notable Players** — Cited online news, tournaments hosted, architecture notes, and famous players who have played the course.
- **Drive & Departure Planner** — Interactive **Leaflet / OpenStreetMap** map with **OSRM** route geometry, distance/time estimate, and a live departure-time calculator (`tee time − drive − warmup − buffer`).
- **Golfer Profile (Async Memory + PII Redaction)** — Handicap, walking vs. buggy preference, club-rental needs, warmup time, and thermal sensitivity saved asynchronously in the background with **Cloud DLP** (or regex fallback) PII scrubbing.
- **Saved Courses & Comparison** — Shortlist courses and compare them side by side.
- **Collapsible Agent Trace Drawer** — Inspect sub-agent routing, Flash vs. Pro model selection, intent-vs-outcome tool events, and the OpenTelemetry trace ID directly in the UI.

---

## Architecture Overview

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full technical deep-dive.

```
User (React Dashboard / Chat)
  └─► GolfTripCoordinatorAgent (gemini-3.1-pro-preview)
        ├─► CourseResearchPipeline (SequentialAgent)
        │     ├─► GatherCourseIntel (ParallelAgent — 5 × gemini-3.5-flash)
        │     │     ├─► CourseProfileAgent   (google_search)
        │     │     ├─► WeatherOutfitAgent   (Nominatim + Open-Meteo)
        │     │     ├─► BookingOptionsAgent  (google_search)
        │     │     ├─► CourseNewsAgent      (google_search)
        │     │     └─► DriveLogisticsAgent  (Nominatim + OSRM)
        │     ├─► TripBriefSynthesizerAgent  (gemini-3.1-pro-preview, strict CourseDossier schema)
        │     └─► QualitySelfEvalAgent       (gemini-3.5-flash, strict QualityAudit schema)
        ├─► QuickWebLookupAgent              (AgentTool wrapping google_search)
        ├─► create_tee_time_hold_and_ics     (FunctionTool, require_confirmation=True)
        └─► get/save_golfer_preferences_async
```

---

## AgentOps Rubric Coverage

| Category | Criteria | Implementation |
|---|---|---|
| **Tool & Interface Design** | Docstrings, Descriptive Naming, Explicit JSON Schemas, Guided Error Handling | `clubhouse_concierge/tools/*` + strict Pydantic v2 `extra="forbid"` schemas & `ToolErrorResponse` in `clubhouse_concierge/schemas.py` |
| **Context & Memory** | Robust System Instructions, History Compaction, Persistent Session State, Async Memory | Constitution prompts in `agent.py` & `sub_agents/*`; `EventsCompactionConfig`; `VertexAiSessionService` / `VertexAiMemoryBankService` + Firestore; `asyncio.create_task` consolidation in `memory/async_memory.py` |
| **Orchestration & Logic** | Multi-Agent Patterns, Strategic Model Routing, Guardrails & Policy Plugins, HITL Hooks | Coordinator + `SequentialAgent` + `ParallelAgent`; `gemini-3.5-flash` vs `gemini-3.1-pro-preview`; `GuardrailPolicyPlugin` + `QualitySelfEvalAgent`; `FunctionTool(..., require_confirmation=True)` + `/api/confirm-tool` |
| **Observability & Tracing** | Structured JSON Logging, Intent vs. Outcome Capture, Distributed Tracing, PII Redaction | `structlog` JSON renderer; `ObservabilityPlugin` (`before_tool_callback` / `after_tool_callback`); OpenTelemetry + Cloud Trace; `PiiRedactor` (Cloud DLP + regex fallback) |
| **Infrastructure & CI/CD** | Automated Evaluation Suites, Infrastructure as Code, Secure Secret Management | `pytest` + `eval/golf_concierge.evalset.json` + `eval/run_eval.py` + `.github/workflows/ci.yml`; Terraform (`terraform/`, default `us-east4`); Google Secret Manager & ADC (zero hardcoded secrets) |

---

## Quick Start

### 1. Local Development (Backend + Frontend)
```bash
# Backend (Python 3.11+)
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Edit .env with your GCP project (Vertex AI) OR set GOOGLE_GENAI_USE_VERTEXAI=FALSE and GOOGLE_API_KEY

uvicorn server.main:app --reload --port 8080

# Frontend (in a second terminal, Node 20+)
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173).

### 2. Using the ADK CLI Directly
The root `clubhouse_concierge` package exports `root_agent` and `app`, so it works natively with ADK CLI workflows (compatible with [Agent Starter Pack](https://github.com/GoogleCloudPlatform/agent-starter-pack) conventions):

```bash
# Interactive ADK Developer UI
adk web .

# Terminal chat session
adk run clubhouse_concierge

# Live evaluation against the golden dataset
adk eval clubhouse_concierge eval/golf_concierge.evalset.json \
  --config_file_path=eval/test_config.json \
  --print_detailed_results
```

### 3. Tests, Lint & Static Eval
```bash
ruff check clubhouse_concierge server tests eval scripts
pytest -v
python eval/run_eval.py --mode static
```

### 4. Live GCP Deployment (`us-east4`)
Follow the complete step-by-step guide in **[docs/GCP_DEPLOYMENT.md](docs/GCP_DEPLOYMENT.md)** (uses Cloud Shell, Cloud Build, Vertex AI Agent Engine, Terraform, Cloud Run, Firestore, Secret Manager, Cloud DLP, and Cloud Trace).

---

## Security & Public Repository Notice
This repository is strictly a standalone, public sample application. It contains **no** proprietary code, API keys, credentials, or real user data. `.env` and `terraform/terraform.tfvars` are gitignored, and `tests/test_security_hygiene.py` runs in CI to guard against accidental secret commits.

## License
Apache-2.0 — see [LICENSE](LICENSE).
