# API Test Intelligence — Automated OpenAPI Test Generation & Validation Platform

## 1. About the Project

**API Test Intelligence** is a full-stack web platform and modular CLI pipeline designed to automate the testing lifecycle of RESTful APIs from an **OpenAPI 3.x** specification (URL or JSON/YAML file).

Instead of writing and maintaining API test suites manually, the platform automatically parses the API contract, generates categorized test scenarios using a resilient Multi-LLM engine (with a deterministic fallback), compiles executable `pytest` suites, runs them against the target server, validates responses against JSON Schemas, and computes objective quality and coverage metrics.

---

## 2. Motivation & Link with InnoBusiness (`inno`)

This project originated from a concrete engineering need while developing **InnoBusiness (`inno`)**, a Spring Boot REST API covering multiple business domains:

- Authentication and role-based access (`POST /api/auth/login`, `POST /api/auth/register`)
- Companies and sites management (`/api/societes`, `/api/societes/{societeId}/sites`, `/api/sites/{id}`)
- Managers, beneficiaries, and activities (`/api/managers`, `/api/beneficiaires`, `/api/activites`)
- Shifts, plannings, reservations, and Excel/CSV imports (`/api/shifts`, `/api/planifications`, `/api/reservations`)

With **43 endpoints** exposed via `/v3/api-docs`, manual testing (e.g., via Swagger UI or Postman) presented several limitations:

1. High time cost to design positive, boundary, negative, and security test cases for every endpoint.
2. Frequent omission of edge cases, invalid payloads, and authorization checks (`401` / `403`).
3. Risk of contract drift between the OpenAPI specification and actual backend responses.

To solve this, **API Test Intelligence** was built to test `InnoBusiness` end-to-end while remaining completely generic and reusable for **any** OpenAPI 3.x REST API.

---

## 3. Architecture & Tech Stack

The system is organized into four main layers:

| Layer | Technologies | Responsibilities |
| :--- | :--- | :--- |
| **Frontend** | React 18, Vite, Tailwind CSS, Recharts, Axios | OpenAPI import, endpoint exploration, scenario review, execution control, interactive dashboards & reports |
| **Backend API** | FastAPI, Uvicorn, SQLAlchemy, SQLite | REST orchestration (`backend/routers/`), persistence (`data/api_test_intelligence.db`), test suite export (`.zip`) |
| **Intelligence & Codegen** | Pydantic, Gemini / OpenRouter / Ollama, Deterministic Engine | OpenAPI parsing, Multi-LLM scenario generation, anti-hallucination filtering, `pytest` code generation |
| **Execution & Evaluation** | Pytest, Requests, `jsonschema` | API health check, JWT handling, test execution, JSON Schema validation, metrics & API Quality Score |

### Repository Structure

```text
ai-api-tester/
├── backend/                  # FastAPI server, SQLAlchemy models, REST routers
│   ├── app.py
│   ├── database.py
│   ├── db_models.py
│   └── routers/              # specs, scenarios, suites, executions, reports, settings
├── modules/
│   ├── analyzer/             # Module 1: OpenAPI 3.x parser & $ref resolver
│   ├── ai_engine/            # Module 2: Multi-LLM + deterministic scenario generator
│   ├── generator/            # Module 3: Pytest code generator & dynamic conftest
│   ├── executor/             # Module 4: Health check & pytest execution runner
│   ├── validator/            # Module 5: JSON Schema contract validator & metrics
│   └── quality/              # Deterministic API Quality Score (0-100)
├── frontend/                 # React + Vite web interface
├── config/                   # Configuration, parsed spec cache, generated scenarios
├── generated_tests/          # Generated pytest files (test_*.py, conftest.py)
├── reports/                  # Execution & validation reports
├── data/                     # SQLite database (api_test_intelligence.db)
├── main.py                   # CLI entry point for Module 1
├── run_backend.py            # FastAPI backend launcher (port 8001)
├── run_module2.py            # CLI runner for scenario generation
├── run_module3.py            # CLI runner for pytest generation
├── run_module4.py            # CLI runner for test execution
└── run_module5.py            # CLI runner for contract validation & reporting
```

---

## 4. Workflow — Step-by-Step Pipeline

The platform follows a five-stage automated workflow from specification import to final evaluation:

### Step 1 — OpenAPI Import & Parsing (`modules/analyzer`)
- **Input:** An OpenAPI 3.x URL (e.g., `http://localhost:8080/v3/api-docs`) or a local JSON/YAML specification file.
- **Processing:** `OpenAPIParser` validates the OpenAPI 3.x structure, recursively resolves internal `$ref` schemas, and extracts every endpoint's HTTP method, path, parameters (`path`, `query`, `header`), `requestBody` schema, expected status codes, tags, and security schemes (`bearerAuth`).
- **Output:** A normalized `APISpecification` model saved to SQLite and `config/parsed_api_spec.json`.

### Step 2 — Intelligent Scenario Generation (`modules/ai_engine`)
- **Multi-LLM Fallback & Deterministic Mode:** Scenarios can be generated using configured LLM providers in fallback order (`gemini -> openrouter -> ollama`) or via the built-in deterministic generator (`deterministic.py`) without external API calls.
- **Four Test Categories:**
  - `positive` (Happy Path): valid payloads and required fields expecting `2xx`.
  - `boundary`: empty strings, extreme values, and limit lengths.
  - `negative`: missing required fields, wrong types, nonexistent IDs expecting `4xx`.
  - `security`: missing or unauthorized tokens expecting `401` / `403` (automatically excluded on public auth endpoints such as `/login` and `/register`).
- **Anti-Hallucination Filter:** `ScenarioGenerator._check()` verifies that generated scenarios do not invent parameters, body fields, or unauthorized HTTP statuses. Invalid scenarios are rejected and logged; valid scenarios are stored in SQLite and editable from the UI.

### Step 3 — Automatic Pytest Code Generation (`modules/generator`)
- Selected scenarios are compiled into resource-grouped `pytest` files (e.g., `test_activites.py`, `test_societes.py`, `test_auth.py`) with category markers (`@pytest.mark.positive`, `@pytest.mark.security`, etc.).
- A shared `conftest.py` (`runtime_conftest.py`) handles:
  - Target `BASE_URL` configuration.
  - Automatic JWT login and `Authorization` header injection.
  - Dynamic placeholder resolution (e.g., `{{existing:id}}`) across dependent endpoints.
  - Response validation via `execute_scenario` and `validate_response`.

### Step 4 — Automated Execution (`modules/executor`)
- **Pre-flight Health Check:** `check_api_health()` ensures the target API is reachable before running tests.
- **Isolated Runner:** `TestExecutor` executes the generated suite via `pytest` with `--continue-on-collection-errors` and records per-test outcomes (`PASSED`, `FAILED`, `SKIPPED`, `ERROR`), latency, and failure traces.

### Step 5 — Contract Validation, Metrics & Quality Score (`modules/validator`, `modules/quality`)
- **Contract Validation:** Validates response payloads against OpenAPI JSON Schemas (including Spring Boot ISO `date-time` formats and `nullable` fields) and isolates server `5xx` errors from test setup issues.
- **Metrics Computed (`ValidationMetrics`):**
  - **Endpoint Coverage:** `(tested_endpoints / total_openapi_endpoints) * 100`
  - **Test Validity Rate:** percentage of tests executing without technical `ERROR`
  - **Pass Rate:** `(passed / total_executed) * 100`
  - **Contract Compliance Rate:** `(schema_compliant_count / schemas_validated) * 100`
  - **Latency:** average and maximum response times (`ms`)
- **API Quality Score (0-100):** `compute_quality_score()` evaluates the OpenAPI specification itself across naming conventions, HTTP semantics, documentation, response codes, error handling, schema consistency, and versioning.

---

## 5. Getting Started

### Prerequisites
- Python 3.11+ (with virtual environment `venv`)
- Node.js 18+ and `npm`
- Optional: Target API running (e.g., `InnoBusiness` Spring Boot on `http://localhost:8080`)

### 1. Run the Backend (FastAPI — Port `8001`)

```powershell
cd C:\SpringBoot\ai-api-tester
.\venv\Scripts\python.exe run_backend.py
```

Backend API and interactive Swagger docs will be available at `http://127.0.0.1:8001/docs`.

### 2. Run the Frontend (React / Vite — Port `5173`)

```powershell
cd C:\SpringBoot\ai-api-tester\frontend
npm install
npm run dev
```

Open the web interface at `http://localhost:5173`.

### 3. Run the Target API (`inno` — Port `8080`, Optional)

```powershell
cd C:\SpringBoot\inno
.\mvnw.cmd spring-boot:run
```

OpenAPI specification endpoint: `http://localhost:8080/v3/api-docs`.

### 4. CLI Pipeline Execution (Alternative to Web UI)

```powershell
cd C:\SpringBoot\ai-api-tester
.\venv\Scripts\python.exe main.py
.\venv\Scripts\python.exe run_module2.py --limit 0
.\venv\Scripts\python.exe run_module3.py
.\venv\Scripts\python.exe run_module4.py --include-destructive
.\venv\Scripts\python.exe run_module5.py
```

---

## 6. Experimental Results on InnoBusiness API

Full-suite campaign executed against the `InnoBusiness` Spring Boot API:

| Metric | Observed Result |
| :--- | :--- |
| **OpenAPI Endpoints Analyzed** | 43 / 43 |
| **Scenarios & Pytest Tests Generated** | 191 |
| **Execution Outcomes** | 164 PASSED, 16 FAILED, 11 SKIPPED, 0 ERROR |
| **Overall Pass Rate** | 85.86% (164 / 191) |
| **Security Tests (`401` / `403`)** | 41 / 41 PASSED (100%) |
| **Boundary Tests** | 4 / 4 PASSED (100%) |
| **Negative Tests** | 86 / 88 PASSED (97.7%) |
| **Total Execution Time** | 15.5 s |
