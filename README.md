# Developer Portfolio — Anxhi (`@anxhicodes`)

Welcome to my central engineering portfolio. This repository serves as the roadmap, architecture hub, and daily progress log for my journey from **Beginner to Professional** across **Software Development**, **Data Science**, **Data Engineering**, **Machine Learning**, **Artificial Intelligence**, and **AI Automation**.

Every project in this portfolio is built to real-world standards: clean modular code, automated tests, clear documentation, conventional Git commits, and strict security hygiene (no committed secrets or dummy code).

---

## Repository Map

Repositories are created progressively as real projects are built—no empty placeholders.

| Domain | Repository | Status | CI | Current Focus |
| :--- | :--- | :--- | :--- | :--- |
| **Portfolio Hub** | [`developer-portfolio`](https://github.com/anxhicodes/developer-portfolio) | Active | [![CI](https://github.com/anxhicodes/developer-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/anxhicodes/developer-portfolio/actions/workflows/ci.yml) | Central roadmap, [`observability/`](./observability/README.md) stack & daily engineering log |
| **Software Development** | [`software-development-projects`](https://github.com/anxhicodes/software-development-projects) | Complete | [![CI](https://github.com/anxhicodes/software-development-projects/actions/workflows/ci.yml/badge.svg)](https://github.com/anxhicodes/software-development-projects/actions/workflows/ci.yml) | Project #1 (v1.2 + CI) & Project #2 (`02-task-management-api` v1.1 + CI) Complete |
| **Data Science** | [`python-data-science`](https://github.com/anxhicodes/python-data-science) | Complete | [![CI](https://github.com/anxhicodes/python-data-science/actions/workflows/ci.yml/badge.svg)](https://github.com/anxhicodes/python-data-science/actions/workflows/ci.yml) | Project #1 Complete (`01-exploratory-data-analysis-toolkit` v1.0 + CI) |
| **Data Engineering** | [`data-engineering-projects`](https://github.com/anxhicodes/data-engineering-projects) | Complete | [![CI](https://github.com/anxhicodes/data-engineering-projects/actions/workflows/ci.yml/badge.svg)](https://github.com/anxhicodes/data-engineering-projects/actions/workflows/ci.yml) | Project #1 (`01-weather-etl-pipeline` v1.0 + CI) & Project #2 (`02-analytics-warehouse-pipeline` v1.0 + CI) Complete |
| **Machine Learning** | [`machine-learning-projects`](https://github.com/anxhicodes/machine-learning-projects) | Complete | [![CI](https://github.com/anxhicodes/machine-learning-projects/actions/workflows/ci.yml/badge.svg)](https://github.com/anxhicodes/machine-learning-projects/actions/workflows/ci.yml) | Project #1 Complete (`01-customer-churn-predictor` v1.2 + CI) |
| **Artificial Intelligence** | [`artificial-intelligence-projects`](https://github.com/anxhicodes/artificial-intelligence-projects) | Complete | [![CI](https://github.com/anxhicodes/artificial-intelligence-projects/actions/workflows/ci.yml/badge.svg)](https://github.com/anxhicodes/artificial-intelligence-projects/actions/workflows/ci.yml) | Project #1 Complete (`01-document-rag-assistant` v1.2 + CI) |
| **AI Automation** | [`ai-automation-lab`](https://github.com/anxhicodes/ai-automation-lab) | Complete | [![CI](https://github.com/anxhicodes/ai-automation-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/anxhicodes/ai-automation-lab/actions/workflows/ci.yml) | Project #1 (`01-automated-code-and-data-ops-agent` v1.0 + CI) & Project #2 (`02-data-pipeline-incident-triage` v1.0 + CI) Complete |

---

## 4-Level Progressive Roadmap (Beginner → Professional)

The goal is **6–8 complete, well-tested, production-minded projects** that grow in depth across four progressive levels.

### Level 1 — Foundations (Beginner)
Focus: clean Python & SQL fundamentals, CLI design, unit testing, Git discipline, and clear documentation.
- **Software Development (`software-development-projects`)**:
  - `01-personal-finance-tracker` — Modular Python + SQLite CLI application for tracking income, expenses, monthly summaries, category breakdowns, and CSV exports, with full unit & CLI test coverage.
- **Data Science (`python-data-science`)**:
  - `01-exploratory-data-analysis-toolkit` — Reproducible data cleaning, statistical profiling, and visualization pipeline on real public datasets with automated data-quality assertions.

### Level 2 — Applied Systems (Intermediate)
Focus: relational databases (PostgreSQL), REST APIs, containerization (Docker), data pipelines, and reproducible ML workflows.
- **Software Development (`software-development-projects`)**:
  - `02-task-management-api` — FastAPI + PostgreSQL REST API with Pydantic validation, migrations, Docker Compose setup, and integration tests.
- **Data Engineering (`data-engineering-projects`)**:
  - `01-weather-etl-pipeline` — Automated Extract-Transform-Load pipeline ingesting public API data into PostgreSQL with schema validation, idempotency, and structured logging.
- **Machine Learning (`machine-learning-projects`)**:
  - `01-customer-churn-predictor` — End-to-end scikit-learn pipeline with feature engineering, cross-validation, model evaluation report, and reproducible inference script.

### Level 3 — Production Engineering (Advanced)
Focus: orchestration, observability, model serving, retrieval-augmented generation (RAG), and evaluation harnesses.
- **Data Engineering (`data-engineering-projects`)**:
  - `02-analytics-warehouse-pipeline` — Multi-layer Bronze/Silver/Gold data modeling pipeline with automated data quality checks and containerized execution.
- **Artificial Intelligence (`artificial-intelligence-projects`)**:
  - `01-document-rag-assistant` — Modular Retrieval-Augmented Generation system with chunking, embeddings, vector indexing, citation tracking, and automated retrieval evaluation.

### Level 4 — Autonomous Systems & Capstone (Professional)
Focus: multi-step AI automation, safety guardrails, CI/CD, testing reliability, and end-to-end system design.
- **AI Automation (`ai-automation-lab`)**:
  - `01-automated-code-and-data-ops-agent` — Guardrailed automation workflows combining structured tool calls, validation gates, reporting, and reproducible test harnesses.
  - `02-data-pipeline-incident-triage` — Structured log/metric anomaly correlator, BM25 + signal runbook matcher, guardrailed remediation runner with bounded retries and verification checks, SQLite lifecycle audit ledger, and triage benchmark harness.

---

## Engineering Standards

- **Testing**: Every feature ships with automated tests verified locally before pushing.
- **Commits**: [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`).
- **Security**: No `.env` files, tokens, credentials, or personal data in version control.
- **Progress Tracking**: All meaningful milestones are logged in [`DAILY_PROGRESS.md`](./DAILY_PROGRESS.md).

---

## Tech Stack

- **Languages**: Python 3.13, SQL, JavaScript / TypeScript (Node.js)
- **Databases**: SQLite, PostgreSQL 16
- **Infrastructure & Tools**: Fedora Linux 42, Git, GitHub CLI (`gh`), Docker

---

## License

MIT License — see [`LICENSE`](./LICENSE) for details.
