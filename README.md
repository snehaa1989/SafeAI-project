# OpsPulse – Service Operations Dashboard

An actionable, full-stack operations dashboard that helps operations leads monitor service usage, identify deteriorating performance and prioritize investigations.

Built as part of the **SafeAI Full-Stack Engineering Take-Home Assignment**.

Repository: https://github.com/snehaa1989/SafeAI-project

## 1. Problem Statement

An operations lead has 30 days of usage data across eight services and approximately ten minutes each morning to understand operational performance.

OpsPulse aims to answer three fundamental questions:

- How are our services performing?
- Which services require immediate attention?
- What has changed over time?

Rather than presenting raw data alone, the dashboard transforms usage records into meaningful metrics, visual trends and actionable insights.

## 2. Features

### Core Functionality

- REST API for serving and aggregating service usage data.
- Interactive operations dashboard.
- Actionable KPI summary cards.
- Service-level filtering.
- Daily usage trend visualization.
- Service performance overview.

### Additional Functionality

- Date range filtering.
- Automatic service deterioration detection.
- Data quality warnings.
- Responsive dashboard layout.
- Loading, error and empty states.
- Automated backend tests.
- Docker-based application setup.

## 3. Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| Styling | Tailwind CSS |
| Visualization | Recharts |
| Data Source | JSON |
| Testing | Pytest |
| Containerization | Docker, Docker Compose |
| Version Control | Git and GitHub |
| AI-Assisted Development | OpenAI Codex |

## 4. Getting Started

### One-command Docker run

Install Docker with the Compose plugin (Docker Desktop on Windows/macOS), start
the engine in Linux-container mode, and open a terminal in this repository root:

```sh
docker compose up --build
```

No `.env`, credentials, database, or paid service is required. The first build
needs Internet access to pull public base images and locked packages. The supplied
`data/service-usage.json` is copied into the backend image at build time, read-only;
the application never downloads the dataset at runtime. No host bind mounts are
required. After startup, the dashboard, scripts and styles are served locally.
FastAPI's optional Swagger UI uses its default public CDN assets.

| Docker resource | URL |
|---|---|
| Dashboard | http://localhost:8080/ |
| Health | http://localhost:8080/api/health |
| Services | http://localhost:8080/api/services |
| Usage | http://localhost:8080/api/usage |
| Dashboard API | http://localhost:8080/api/dashboard |
| API documentation | http://localhost:8080/docs |

Only host port **8080** is published, bound to loopback. Nginx listens on container
port 80 and forwards `/api/` to `backend:8000` on the Compose network. The browser
always requests relative `/api/...` URLs on the same origin; it never needs to
resolve the Docker-only `backend` hostname. Query parameters are preserved. The
backend is not published on a host port, so local development can run separately.

The backend health check verifies the API after dataset loading. Empty or entirely
unusable datasets remain healthy so the frontend can explain their empty state;
unreadable files or malformed JSON prevent startup. Compose waits for the backend
to be healthy before starting Nginx. The frontend health check verifies both its
HTML route and the API proxy. Inspect startup with `docker compose ps` or
`docker compose logs`. Stop with:

```sh
docker compose down
```

If port 8080 is occupied, change only the host side of `127.0.0.1:8080:80` in
`compose.yaml`; the relative API URLs require no frontend rebuild configuration.

**Windows / OneDrive:** this workspace's source files carry OneDrive reparse-point
metadata. Docker rejected that context with `invalid file request`. Use a normal
local clone outside OneDrive (for example `C:/src/opspulse`) and run the same command.
Verification uses byte-identical source inputs copied outside the synced folder;
no source or dataset contents are changed to address this host filesystem issue.

### Container verification (6–7 December 2026)

Executed `docker compose up --build` with Docker Desktop's Linux engine using
the identical build inputs outside OneDrive. Both images built successfully and
both containers reported **healthy**. Startup verification found and fixed a
dataset-directory permission issue; the backend runs as UID 10001 and the JSON
file has mode 0444.

- Frontend HTML, JavaScript and CSS returned HTTP 200 through port 8080.
- `/api/health`, `/api/services`, `/api/usage` and `/api/dashboard` returned HTTP 200
  through the same-origin proxy. The dashboard contained 238 usable records,
  eight services and 30 daily points; its error rate matched errors / requests.
- Filtering `search` from 2026-10-24 through 2026-10-30 returned seven days and
  1,564,182 requests, matching the filtered usage records. Unknown services,
  reversed dates and malformed dates returned HTTP 422.
- Browser checks confirmed the chart, KPIs and table updated with service/date
  filters and reset correctly. No browser console errors or warnings were recorded.
- The packaged dataset SHA-256 matched the original:
  `b819e48538d09905f4a7a8b7c9cafab2da390ae0dc642480c698ec87220412c3`.

This verifies Linux amd64 containers on this machine. Other platforms were not
executed, and a direct build from this OneDrive folder remains blocked by its
filesystem metadata; use a normal local clone as described above.

The final review reran `docker compose up --build -d --wait`: both services were
healthy. API smoke tests also covered the missing web-gateway day (null metrics),
out-of-range dates, and invalid filters on both usage and dashboard endpoints.
Desktop/mobile browser checks covered service/date filters, reset, invalid-date
errors and the no-observations view. The backend-loading state was reviewed in
code; a deliberately slow or disconnected backend was not simulated in the browser.

### Reproducible dependencies

- `package-lock.json` locks the complete JavaScript tree; the frontend image runs
  `npm ci` and then `npm run build`, serving only the resulting assets from Nginx.
- `uv.lock` locks Python dependencies. `backend/requirements.txt` is exported from
  that lock with exact versions and hashes; Docker uses `pip --require-hashes`.
  It includes runtime dependencies only. Regenerate after intentional lock updates:

```sh
uv export --frozen --no-dev --no-emit-project --output-file backend/requirements.txt
```

- Python, Node, and Nginx base images are pinned by multi-platform manifest digest.
- Build contexts exclude virtual environments, node_modules, generated assets,
  Git metadata, and secrets. Dockerfile-specific ignore files allow only required
  inputs. The backend runs as an unprivileged user.

### Local development without Docker

Prerequisites: Node.js 22.12+ (or a compatible newer version) and `uv`. From the
repository root, install the locked dependencies once:

```sh
npm ci
uv sync --frozen --python 3.12
npm run dev
```

`npm run dev` starts FastAPI and Vite, waiting for backend readiness. It can reuse
an already running OpsPulse backend. Open http://127.0.0.1:5173/; Vite proxies API
requests to http://127.0.0.1:8000. Local Swagger UI is at http://127.0.0.1:8000/docs.
Stop the launcher with Ctrl+C. To run each process in its own terminal instead:

```sh
uv run --frozen --python 3.12 python -m uvicorn backend.main:app --reload
npm run dev:frontend
```

Checks from the repository root:

```sh
uv run --frozen --python 3.12 --group dev python -m pytest -ra
npm run build
```

## 5. System Architecture

The application follows a lightweight client-server architecture with a clear separation between data processing and presentation.

```mermaid
flowchart TD
    A[Raw JSON Dataset] --> B[Data Normalization]
    B --> C[Data Validation]
    C --> D[Aggregation and KPI Engine]
    D --> E[Service Deterioration Detection]
    D --> F[FastAPI REST API]
    E --> F
    F --> G[React Dashboard]
    G --> H[KPI Cards]
    G --> I[Usage Charts]
    G --> J[Service Performance Table]
    G --> K[Actionable Insights]
```

### Backend Responsibilities

- Loading the source dataset.
- Validating and normalizing records.
- Handling data inconsistencies.
- Filtering records.
- Calculating aggregated metrics.
- Identifying concerning service trends.
- Returning structured API responses.

### Frontend Responsibilities

- Rendering operational metrics.
- Managing filter selections.
- Displaying charts and service summaries.
- Presenting actionable insights.
- Handling loading, error and empty states.

Keeping business logic in the backend ensures consistent calculations across the application and makes the data-processing logic independently testable.

## 6. Project Structure

```text
backend/
  main.py, data.py, insights.py
  tests/
  requirements.txt           Hashed runtime export from uv.lock
  Dockerfile
  Dockerfile.dockerignore
frontend/
  index.html
  src/
  nginx.conf
  Dockerfile
  Dockerfile.dockerignore
data/service-usage.json
scripts/dev.mjs
compose.yaml
.dockerignore
.gitignore
.gitattributes
pyproject.toml, uv.lock
package.json, package-lock.json
vite.config.ts, tsconfig.json
postcss.config.js, tailwind.config.js
README.md
```

## 7. Dataset

The application uses the service usage dataset provided as part of the assignment.

**Source:** https://hiring.safeai.global/datasets/service-usage.json

The local JSON contains **241 source records**, covering **2026-10-01 through
2026-10-30**, inclusive. All records have seven fields: `date` (ISO date), `service`
and `region` (strings), `requests` and `errors` (integer counts), `p95_ms` (daily
latency in milliseconds, nullable), and `cost_usd` (daily cost in USD).

Canonical services: auth-api, ledger, media-resize, notifications, payments-api,
reports, search and web-gateway. Regions present: ap-south-1, ap-southeast-1,
eu-west-1 and us-east-1. Each canonical service has one region in the usable data.

The original dataset is preserved separately from the data-processing logic to ensure traceability and reproducibility.

## 8. Data Quality and Handling

Operational datasets are rarely perfect. Incorrectly interpreting incomplete or inconsistent records can result in misleading operational decisions.

The data-processing layer is designed around the following principles:

| Data Quality Concern | Handling Strategy |
|---|---|
| Missing values | Preserve unknown values rather than automatically replacing them with zero. |
| Duplicate records | Identify duplicates and apply explicit deduplication rules where appropriate. |
| Conflicting records | Flag inconsistencies rather than silently selecting arbitrary values. |
| Invalid numeric values | Validate values against the expected metric constraints. |
| Inconsistent service names | Normalize confirmed naming variations without merging unrelated services. |
| Invalid dates | Validate dates before chronological aggregation. |
| Missing observations | Distinguish unavailable observations from genuine zero usage. |
| Empty results | Return meaningful empty responses without calculation failures. |
| Division by zero | Return an unavailable metric rather than a misleading percentage. |

### Observed Dataset Issues

Source row numbers below are one-based positions in the original JSON array.

| Confirmed issue | Exact evidence | Handling |
|---|---|---|
| One exact duplicate | Rows 90 and 91: payments-api, 2026-10-12, ap-south-1; 92,895 requests, 280 errors, 167 ms, $92.04 | Keep row 90; exclude row 91 from aggregation |
| Two conflicting records after case normalization | Rows 147 and 152: payments-api / Payments-API, 2026-10-19, ap-south-1; 95,398 vs 588,035 requests | Normalize identity, exclude both conflicting rows from metrics, expose both originals in warnings; do not guess which is correct |
| Two missing latency values | Row 38: media-resize, 2026-10-05; row 114: auth-api, 2026-10-15 | Keep null; other valid metrics remain usable |
| One negative cost | Row 67: search, 2026-10-09, cost_usd = -130.28 | Treat cost as unknown because credit semantics are unspecified; preserve original warning; omit its matching requests from the unit-cost denominator |
| One absent source service-day | web-gateway, 2026-10-19 | Leave a gap; do not relabel row 152 as web-gateway |

After normalization: **238 usable records**, **3 excluded** (one duplicate and
two conflicts), **2 corrected** (identity and cost), and **3 incomplete** records.
Categories overlap. There are **238 / 240 usable service-days**: payments-api and
web-gateway both lack a usable observation on October 19. Latency is available in
236 usable records and cost in 237. There are no other missing fields, invalid
dates, invalid request/error counts, or missing calendar dates across the fleet.
Records are sorted chronologically; warnings retain exact source records.

The guiding principle is to prioritize trustworthy metrics over artificially complete data.

## 9. Key Performance Indicators

The dashboard is designed to present a small number of metrics that support operational decisions.

### Overall Error Rate

The first KPI card is calculated from usable records in the selected service/date range:

```text
Error Rate (%) = Total Errors / Total Requests × 100
```

Aggregating counts before calculating the percentage avoids the inaccuracies associated with averaging individual daily error rates.

**Why it matters:** Helps identify potential reliability concerns.

### Highest Daily Service P95

The second card is the maximum observed `p95_ms`, with its service and date.
It identifies the worst observed daily tail-latency value for investigation.
It is not an average or a pooled fleet/window P95; raw request latencies are absent.

### Cost per 1,000 Requests

The third card is `1,000 × sum(valid cost_usd) / sum(requests on those same records)`.
It highlights unit-cost differences worth investigating. Records with unknown cost
contribute neither cost nor requests to this ratio. Coverage is displayed beside it.
No request volume or zero denominator yields null, displayed as “No data”.

Usage totals appear above the chart and in the table, rather than as a fourth KPI.
All cards use the selected range; week-over-week comparisons are in the attention
section and table. Missing observations are not zero. Fleet daily totals include
only observed records and may be partial; the chart and quality notice state this.

## 10. Automatic Service Deterioration Detection

Implemented in `backend/insights.py`. These are **heuristics, not contractual
service-level objectives**. No machine learning or external API is used.

Compare the seven calendar days ending on the selected end date with the preceding
seven days. Both complete windows must fit inside the selected range. This uses
the dataset dates, not today's date. Both weeks include each weekday once.
Require seven distinct usable daily observations per window, in the same single
region. Missing or excluded days are not filled with zero.

| Metric | Alert rule | Minimum evidence | Attention |
|---|---|---|---|
| Request-weighted error rate | Increase >= 0.5 percentage points AND >= 50% relative | >= 1,000 requests/week, >= 100/day, >= 20 current-week errors | High |
| Median daily P95 latency | Increase >= 30% AND >= 50 ms | Same volume floor; all 14 latency values; positive previous median | High |
| Weekly requests | Absolute change >= 50% AND >= 10,000 requests | >= 1,000 previous-week requests; both weeks fully observed | Medium for decline; informational capacity review for growth |

Error rate uses sum(errors) / sum(requests). A zero previous error rate produces
null relative change; absolute and event-count gates still apply. A large relative
percentage alone cannot trigger an alert. Median daily P95 is a trend statistic,
not a combined weekly P95. Missing latency suppresses only that metric, allowing
error/usage comparisons when their evidence is sufficient.

Explicitly observed zero current traffic can generate a traffic-decline insight,
but no performance-rate claim. Missing traffic days cannot. A zero or tiny previous
usage baseline is insufficient. Growth alone never marks a service as deteriorating.
Traffic insights explain separately whether performance worsened, showed no change
under the rules, or could not be fully assessed. A decline alone does not establish
an outage. Investigation steps are suggestions, not root-cause conclusions.

Ranking: error degradation first (current errors, then percentage-point change),
latency degradation next (current requests, then relative change), traffic decline,
then traffic growth (absolute request change). Service name breaks ties. This
prioritizes observed impact without inventing service criticality. One service
can have separate error and latency insights.

Each insight includes service, metric and label, previous/current values and units,
absolute and relative changes, attention level, explanation (`message`), suggested
investigation (`action`), and dated previous/current periods. The API returns all
ranked insights plus `insight_default_limit: 3`; the UI shows at most three initially
and offers explicit expansion. Changing filters resets the limit. The service table
follows the same insight ranking and displays traffic changes separately.

No alerts are generated merely for insufficient data. Service-level
`unavailable_reasons` explicitly explains each skipped metric; the existing quality
notice retains source issues. With no performance deterioration, the UI shows a
neutral message (or says evidence is insufficient). Traffic review signals can
still appear. Costs remain a KPI, not an alert metric, because no budget or cost
credit semantics were supplied.

For the actual full dataset, search produces two high-attention insights: error
rate and latency. The October 19 gaps prevent complete comparisons for payments-api
and web-gateway. Other services are not forced into alerts.

The backend suite includes regression tests for tiny
denominators, zero baselines, missing observations, exact thresholds, traffic-only
changes and ranking. TypeScript and the Vite production build pass. Live API and
browser checks confirmed search's two insights (0.84% to 2.70% error rate; 264 ms
to 1,102 ms median daily P95), auth-api's neutral state, and suppression for a
seven-day selection. No browser console errors or warnings were observed.

## 11. API Reference

### Health Check

```http
GET /api/health
```

Returns the application health status.

### Get Available Services

```http
GET /api/services
```

Returns the available service names for dashboard filtering.

### Get Usage Records

```http
GET /api/usage
```

Returns normalized usage records.

### Get Dashboard Summary

```http
GET /api/dashboard
```

Returns aggregated metrics, time-series data, service summaries and actionable insights.

### Filter by Service

```http
GET /api/dashboard?service=<service-name>
```

### Filter by Date Range

```http
GET /api/dashboard?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
```

### Combined Filtering

```http
GET /api/dashboard?service=<service-name>&start_date=YYYY-MM-DD&end_date=YYYY-MM-DD
```

Interactive API documentation is available through FastAPI Swagger UI:

http://localhost:8080/docs

## 12. Testing

The testing strategy prioritizes correctness of the data-processing logic because inaccurate operational metrics can lead to incorrect decisions.

Important test scenarios include:

- Data normalization.
- Duplicate record handling.
- Missing value handling.
- KPI aggregation.
- Service filtering.
- Date range filtering.
- Empty datasets.
- Division-by-zero handling.
- Service deterioration detection.
- API response validation.

### Run Backend Tests

From the repository root:

```bash
uv run --frozen --python 3.12 --group dev python -m pytest -ra
```

The suite uses small deterministic synthetic records and temporary JSON files.
The supplied dataset is used separately for regression checks on confirmed anomalies.
FastAPI TestClient exercises startup and HTTP routing without requiring a running server.

### Verify Frontend Build

From the repository root:

```bash
npm ci
npm run build
```

### Test Results

| Verification | Result |
|---|---|
| Complete Pytest suite | 43 executed, 43 passed, 0 failed, 0 skipped |
| Backend unit/regression tests | 38 passed |
| API integration tests using TestClient | 5 passed, included in total |
| Service filtering | Passed, including isolation across KPI/daily/service responses |
| Inclusive date filtering | Passed, including both boundaries and a single-day range |
| Frontend build/rendering | Production build passed in Docker; browser rendering and filtering verified |
| Docker Compose startup | Both containers healthy; live API and browser checks passed (see Container verification) |

Latest full run (7 December 2026): Python 3.12.13, pytest 9.2.0; 43 passed in 0.97 seconds.
One Starlette deprecation warning concerns its HTTPX TestClient adapter; no test
failed. Review added two regression cases and fixed floating-point threshold
roundoff; existing expected values were not changed to obtain this result.

| Important tests | Behavior protected |
|---|---|
| `test_confirmed_quality_rules_preserve_originals_and_count_source_rows` | Exact duplicates counted once; both conflicting identities excluded with originals visible; negative cost becomes null; source data remains unchanged; overlapping issue counts count distinct rows |
| `test_service_filter_isolates_kpis_daily_values_and_service_summaries` | Other services and out-of-range records cannot contaminate totals, request-weighted error rates, unit cost, or worst daily P95 attribution |
| `test_date_filter_includes_both_boundaries` | Inclusive start/end, one-day selection, chronological order, and no-result ranges |
| `test_missing_day_is_a_gap_and_missing_cost_uses_paired_denominator` | Missing days stay null; incomplete costs exclude matching requests from the unit-cost denominator; coverage remains explicit |
| Missing/zero tests | Empty observations and missing metrics stay null; observed zero counts stay zero; nonzero spend with zero requests yields undefined unit cost rather than division by zero |
| `test_api_integration_with_temporary_source` | File loading, normalized service queries, effective dates, filtered usage/summary consistency, null serialization, 422 validation, and unchanged source bytes through real FastAPI request handling |
| `test_insights.py` | Meaningful deterioration with sufficient evidence; suppression for missing days, short windows, tiny denominators and low error counts; exact thresholds, zero baselines, traffic versus degradation, and deterministic ranking |

Limitations: TestClient does not exercise live network sockets, browser behavior,
deployment, or concurrency. Synthetic cases are targeted examples, not exhaustive
fuzz/property tests. Passing tests establishes the documented rules, not that
heuristic thresholds are appropriate for every production service.

## 13. Engineering Decisions and Trade-offs

### JSON Instead of a Database

The supplied dataset is small and static. Introducing a database would increase infrastructure complexity without providing significant value for the current requirements.

### Backend-Side Aggregation

Calculating metrics on the backend provides a consistent source of truth, reduces duplicated logic and simplifies frontend components.

### Rule-Based Insights Instead of AI

Deterministic rules are easier to understand, test and debug. Machine learning would introduce unnecessary complexity given the limited historical data.

### Lightweight Frontend State Management

React's built-in state management is sufficient for service selection, date filtering and API response handling. A dedicated global state management library is unnecessary for this scope.

### Docker-Based Execution

Docker Compose provides a consistent execution environment and reduces setup friction for reviewers.

### Prioritizing Functionality Over Complexity

The assignment focuses on helping an operations lead make decisions. Architectural decisions therefore prioritize correctness, readability, usability and reproducibility over unnecessary abstractions.

## 14. Error Handling

The application is designed to handle:

- Missing or malformed dataset files.
- Invalid filter parameters.
- Invalid date ranges.
- Unknown services.
- Empty filtered results.
- Missing metric values.
- Backend connectivity failures.
- Non-success HTTP responses and malformed JSON responses.

The frontend communicates unavailable data and failures explicitly rather than displaying fabricated metrics.

## 15. AI-Assisted Development

OpenAI Codex was selected as the development assistant for this assignment.

The development workflow was structured around:

1. Understanding the assignment and inspecting the dataset.
2. Reviewing and simplifying the proposed architecture.
3. Implementing the backend and data-processing logic.
4. Building the frontend dashboard.
5. Adding deterministic operational insights.
6. Writing and executing automated tests.
7. Reviewing implementation correctness.
8. Preparing documentation and submission checks.

The objective was to use AI as an engineering collaborator while maintaining human oversight of architectural decisions, data handling, testing and trade-offs.

Codex inspected the supplied data, implemented the application, ran backend tests,
compiled TypeScript and the production bundle, and exercised the Docker deployment
and browser filters. Review found and corrected threshold roundoff and deployment
health-check behavior. Verification details and limitations are recorded here.

## 16. Known Limitations

- The application is designed around a static dataset rather than real-time service telemetry.
- Historical coverage is limited to the supplied dataset.
- Deterioration thresholds are heuristic and may require adjustment for individual services.
- The dashboard identifies symptoms and trends but does not establish root causes.
- Authentication and authorization are outside the scope of this assignment.

- Service search is not implemented; the eight-service dropdown is sufficient for the core task.
- Runtime API payloads are trusted to match the typed backend contract; TypeScript is not runtime schema validation.
- Multi-region weekly comparisons are deliberately suppressed; rules assume one comparable daily observation per service.
- Docker was executed on Linux amd64 only; OneDrive build contexts can fail as documented above.
- Swagger UI uses public CDN assets. The dashboard itself uses locally served assets.
- Secret-pattern scanning found no embedded credentials in source/configuration;
  this is not a comprehensive dependency vulnerability audit or proof of provenance.

## 17. What I Would Change With More Time

I would evaluate service-specific historical baselines beyond the existing completeness checks.

A fixed threshold may not accurately represent normal behavior across services with different usage patterns. Service-specific baselines would make alerts more meaningful, reduce unnecessary warnings and help the operations lead distinguish genuine deterioration from expected fluctuations.

I would also evaluate the detection logic against a larger historical dataset before relying on it for production operational decisions.

## 18. Security Considerations

- No external API credentials are required.
- No proprietary employer code is included.
- Sensitive configuration files should not be committed.
- API inputs are validated.
- The original dataset is kept separate from application logic.

The application is intended as a self-contained engineering assessment rather than a production-ready monitoring platform.

## 19. Author

**KNVS Sai Sneha**

Software Engineer | Full Stack & Applied AI Engineer

Developed for the SafeAI Full-Stack Engineering Take-Home Assignment.

---

**OpsPulse — Turning imperfect operational data into actionable decisions.**
