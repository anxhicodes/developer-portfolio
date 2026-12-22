# Local Observability Stack (Prometheus + Grafana)

Unified local monitoring stack for the containerized REST serving endpoints across the portfolio:

- [`01-customer-churn-predictor`](https://github.com/anxhicodes/machine-learning-projects/tree/main/01-customer-churn-predictor) (`churn-api`, `/metrics`)
- [`01-document-rag-assistant`](https://github.com/anxhicodes/artificial-intelligence-projects/tree/main/01-document-rag-assistant) (`rag-api`, `/metrics`)
- [`02-task-management-api`](https://github.com/anxhicodes/software-development-projects/tree/main/02-task-management-api) (`task-api`, `/metrics`)

## Architecture

```text
  churn-api (:8001 -> :8000/metrics) ──┐
  rag-api   (:8002 -> :8000/metrics) ──┼──▶ Prometheus (:9090) ──▶ Grafana (:3000)
  task-api  (:8003 -> :8000/metrics) ──┘        │                    ├─ ML & AI Serving Dashboard
                                                │                    └─ Task Management API Dashboard
                                                └─ Alert Rules (alerts.yml)
```

## Directory Structure

```text
observability/
├── .env.example
├── docker-compose.yml                         # Prometheus + Grafana scraping host-exposed APIs
├── docker-compose.full.yml                    # Full 5-service stack (requires sibling repos)
├── smoke_test.py                              # Live HTTP, /metrics, Prometheus & Grafana smoke test
├── validate.py                                # Offline config, alert, and PromQL metric validator
├── prometheus/
│   ├── prometheus.yml                         # Docker-network scrape targets (churn-api, rag-api, task-api)
│   ├── prometheus.host.yml                    # Host-gateway scrape targets (:8001, :8002, :8003)
│   └── alerts.yml                             # Availability, error, latency, abstention & citation alerts
├── grafana/
│   ├── dashboards/
│   │   ├── ml-ai-serving.json                 # Auto-provisioned 18-panel ML & AI Grafana dashboard
│   │   └── task-management-api.json           # Auto-provisioned 12-panel Task API Grafana dashboard
│   └── provisioning/
│       ├── dashboards/dashboards.yml
│       └── datasources/prometheus.yml
└── tests/
    ├── test_observability.py                  # Automated schema, PromQL, and live contract tests
    └── test_smoke_test.py                     # Unit and stub-server tests for smoke_test.py
```

## Quickstart

### Option A — Full 5-Service Local Stack (Recommended)

When `machine-learning-projects`, `artificial-intelligence-projects`, and `software-development-projects` are cloned alongside `developer-portfolio`:

```bash
cp .env.example .env
docker compose -f docker-compose.full.yml up --build -d
```

Endpoints:
- Churn Predictor API: `http://localhost:8001/health` (`POST /predict`, `POST /predict/batch`, `GET /metrics`)
- Document RAG Assistant API: `http://localhost:8002/health` (`POST /retrieve`, `POST /ask`, `GET /metrics`)
- Task Management API: `http://localhost:8003/health` (`POST /api/v1/projects`, `POST /api/v1/tasks`, `GET /metrics`)
- Prometheus UI & Targets: `http://localhost:9090/targets`
- Grafana Dashboards (`ML & AI Serving Observability` & `Task Management API Observability`): `http://localhost:3000` (default credentials from `.env.example`)

Generate load to populate live charts using each service's built-in HTTP benchmark CLI:

```bash
churn_predictor benchmark --url http://127.0.0.1:8001 --requests 40 --concurrency 4 --mode batch
rag_assistant benchmark --url http://127.0.0.1:8002 --requests 30 --concurrency 4 --retrieval-mode rrf
```

### Option B — Prometheus + Grafana Scraping Host Services

If you run `churn-api` on port `8001` (`CHURN_API_PORT=8001`), `rag-api` on port `8002` (`RAG_API_PORT=8002`), and `task-api` on port `8003` (`TASK_API_PORT=8003`) separately:

```bash
cp .env.example .env
docker compose up -d
```

## Monitored Metrics & Alerts

### Customer Churn Predictor (`churn-predictor`)
- `churn_service_uptime_seconds`
- `churn_http_requests_total` (`method`, `path`, `status`)
- `churn_inference_request_duration_ms_bucket` / `_sum` / `_count`
- `churn_predictions_total` (`model`, `label="retained"|"churn"`)
- `churn_risk_tier_predictions_total` (`model`, `tier="low"|"medium"|"high"`)
- `churn_predicted_probability_mean`
- `churn_batch_requests_total`
- `churn_inference_errors_total` (`kind="validation"|"internal"`)

### Document RAG Assistant (`document-rag-assistant`)
- `rag_service_uptime_seconds`, `rag_index_documents`, `rag_index_chunks`
- `rag_http_requests_total` (`method`, `path`, `status`)
- `rag_request_duration_ms_bucket` / `_sum` / `_count`
- `rag_queries_total` (`endpoint`, `retrieval_mode`)
- `rag_multi_hop_queries_total`, `rag_retrieved_chunks_total`
- `rag_answers_total` (`grounded="true"|"false"`)
- `rag_citation_verifications_total` (`valid="true"|"false"`)
- `rag_synthesis_mode_total` (`mode`)
- `rag_answer_confidence_mean`
- `rag_errors_total` (`kind="validation"|"internal"`)

### Task Management API (`task-management-api`)
- `task_api_uptime_seconds`
- `task_api_http_requests_total` (`method`, `path`, `status`)
- `task_api_request_duration_ms_bucket` / `_sum` / `_count`
- `task_api_errors_total` (`kind="client"|"server"`)
- `task_api_projects_total` (`archived="false"|"true"`)
- `task_api_tasks_total` (`status="todo"|"in_progress"|"blocked"|"done"`)
- `task_api_overdue_tasks`, `task_api_tags_total`, `task_api_comments_total`

### Alert Rules (`prometheus/alerts.yml`)
- `ChurnPredictorDown`, `RagAssistantDown`, `TaskManagementApiDown`, `TaskApiHighServerErrorRate` (`critical`)
- `ChurnInferenceHighErrorRate`, `ChurnInferenceHighP95Latency` (`warning`)
- `RagHighAbstentionRate`, `RagCitationVerificationFailures`, `RagHighP95Latency` (`warning`)
- `TaskApiHighClientErrorRate`, `TaskApiHighP95Latency` (`warning`)

## Validation

Run the offline configuration, alert-rule, and PromQL contract checks:

```bash
python3 validate.py
python3 -m unittest discover -s tests -t . -v
```

When the full Compose stack is running locally, verify live inference/RAG requests, `/metrics` scrapes, Prometheus targets/rules, and Grafana provisioning end-to-end:

```bash
python3 smoke_test.py --timeout-seconds 120
```
