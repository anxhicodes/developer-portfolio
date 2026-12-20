# Daily Engineering Progress Log

This log records real, verified engineering work completed across the portfolio. Every entry corresponds to tested code, documentation, or infrastructure pushed to GitHub.

---

## Backlog & Next Priority Tasks

1. **Software Development (`software-development-projects`) — Push Pending CI Commit (`02c7cf0`)**:
   - Refresh local GitHub CLI OAuth scopes with `workflow` permission (`gh auth refresh -h github.com -s workflow`) and push commit `02c7cf0` (`.github/workflows/ci.yml`) to `origin/main`.
2. **Data Science (`python-data-science`) — Project #1 (`01-exploratory-data-analysis-toolkit`)**:
   - Add GitHub Actions CI workflow (`.github/workflows/ci.yml`) after `workflow` scope is active, and extend the toolkit with grouped categorical aggregations and multi-dataset comparison summaries.

---

## Log Entries

### 2026-12-20 21:12 CET — Project #1 CI Verification & Data Science Repo Initialization (`python-data-science` v0.1.0)
- **Repositories**:
  - [`anxhicodes/software-development-projects`](https://github.com/anxhicodes/software-development-projects) — Verified local CI commit `02c7cf0` (`.github/workflows/ci.yml`, `tests/__init__.py`); remote push is pending GitHub OAuth `workflow` scope (`gh auth refresh -h github.com -s workflow`).
  - [`anxhicodes/python-data-science`](https://github.com/anxhicodes/python-data-science) — Created public repository and pushed initial vertical slice for `01-exploratory-data-analysis-toolkit` (`8d4ade9` on `main`).
  - [`anxhicodes/developer-portfolio`](https://github.com/anxhicodes/developer-portfolio) — Updated Repository Map (`python-data-science` marked Active), backlog, and progress log.
- **What Was Built**:
  - Initialized `python-data-science` with `.gitignore`, MIT `LICENSE`, root `README.md`, and `01-exploratory-data-analysis-toolkit` (`v0.1.0`).
  - Implemented modular EDA pipeline in `src/eda_toolkit/`: `models.py` (typed dataclasses and `ValidationError`), `loader.py` (CSV parsing, null-token normalization, dominant-threshold type inference), `cleaner.py` (whitespace trimming, type coercion, sparse-row dropping, deduplication, deterministic imputation, CSV export), `profiler.py` (descriptive stats, quartiles/IQR, Fisher-Pearson skewness, Tukey outlier counts, pairwise Pearson correlation matrix), `quality.py` (10 declarative assertion rules + JSON contract loader), `visualizer.py` (pure-Python SVG histograms, bar charts, and correlation heatmap), `reporter.py` (JSON, Markdown, and self-contained HTML5 dashboard), and `cli.py` (`profile`, `clean`, `validate`, `report`).
  - Added realistic sample dataset and quality contract in `examples/` (`retail_orders_sample.csv`, `retail_orders_contract.json`) plus comprehensive `unittest` coverage across `tests/`.
- **Verification**:
  - `software-development-projects`: ran `python3 -m unittest discover -s 01-personal-finance-tracker/tests -t 01-personal-finance-tracker -v` — **30/30 tests passed** (`0.219s`).
  - `python-data-science`: ran `python3 -m unittest discover -s 01-exploratory-data-analysis-toolkit/tests -t 01-exploratory-data-analysis-toolkit -v` — **12/12 tests passed** (`0.040s`).
  - Ran end-to-end CLI smoke test (`report --clean --impute-numeric median`) on `examples/retail_orders_sample.csv` with `examples/retail_orders_contract.json` in a temporary directory — cleaned 15 to 14 rows and passed **9/9** quality checks.
  - Verified `git status` and content hygiene across repositories (zero `.env`, secret, temporary database, or generated output artifacts staged or tracked).
- **Next Recommended Task**:
  - Refresh GitHub CLI `workflow` scope (`gh auth refresh -h github.com -s workflow`), push `02c7cf0` on `software-development-projects`, and add `.github/workflows/ci.yml` plus grouped categorical breakdowns to `01-exploratory-data-analysis-toolkit`.

### 2026-12-20 20:03 CET — Project #1: JSON Backup Export & Schema-Validated Import (v1.2)
- **Repositories**:
  - [`anxhicodes/software-development-projects`](https://github.com/anxhicodes/software-development-projects) — Implemented versioned JSON backup export and schema-validated import/restore in `01-personal-finance-tracker` (`1fc5e5e` on `main`).
  - [`anxhicodes/developer-portfolio`](https://github.com/anxhicodes/developer-portfolio) — Updated backlog and logged daily verification entry.
- **What Was Built**:
  - Added `BackupTransactionRecord`, `BackupBudgetRecord`, `BackupExportResult`, `BackupImportResult`, and `validate_iso_timestamp` in `models.py`.
  - Added chronological listing (`ascending=True`) and atomic `restore_backup(..., replace=...)` (including `sqlite_sequence` reset on `replace`) in `database.py`.
  - Added `export_to_json` and `import_from_json` in `service.py` with `schema_version: 1` validation, strict type/consistency checks (`amount_cents` vs `amount`, `limit_cents` vs `limit`, ISO dates/timestamps, duplicate budget detection), and `merge` / `replace` modes.
  - Added `backup export --output ...` and `backup import --input ... --mode merge|replace` CLI subcommands in `cli.py`.
  - Updated `01-personal-finance-tracker/README.md`, `software-development-projects/README.md`, `pyproject.toml`, and `__init__.py` to v1.2.0.
- **Verification**:
  - Ran `PYTHONPATH=src python3 -m unittest discover -s tests -v`: **30/30 tests passed** (`0.158s`).
  - Ran end-to-end CLI smoke test in a temporary directory verifying `backup export`, `backup import --mode replace`, and restored `summary --month`.
  - Verified `git status` and `git ls-files --others --exclude-standard` (zero `.env`, secret, or temporary database files staged or untracked).
- **Next Recommended Task**:
  - Add a GitHub Actions CI workflow (`.github/workflows/ci.yml`) to `software-development-projects` to run the `unittest` suite automatically on every push and pull request.

### 2026-12-20 — Project #1: Monthly Category Budgets & Overspending Alerts (v1.1)
- **Repositories**:
  - [`anxhicodes/software-development-projects`](https://github.com/anxhicodes/software-development-projects) — Implemented per-category monthly budget limits and overspending alerts in `01-personal-finance-tracker` (`47cbf84` on `main`).
  - [`anxhicodes/developer-portfolio`](https://github.com/anxhicodes/developer-portfolio) — Updated backlog and logged daily verification entry.
- **What Was Built**:
  - Added `CategoryBudget` and `BudgetStatus` dataclasses plus shared `normalize_category` helper in `models.py`.
  - Added SQLite `budgets` table (`category`, `limit_cents`, `updated_at`) and repository methods (`set_budget`, `get_budget`, `list_budgets`, `delete_budget`) in `database.py`, with expense-only monthly budget evaluation inside `summarize(month=...)`.
  - Added validated budget management methods in `service.py` and CLI subcommands (`budget set`, `budget list`, `budget delete`) plus `[OK]` / `[OVER BUDGET]` status lines and `Overspending Alerts` in `summary --month`.
  - Updated `01-personal-finance-tracker/README.md`, `software-development-projects/README.md`, `pyproject.toml`, and `__init__.py` to v1.1.0.
- **Verification**:
  - Ran `PYTHONPATH=src python3 -m unittest discover -s tests -v`: **24/24 tests passed** (`0.101s`).
  - Ran end-to-end CLI smoke test on a temporary SQLite database verifying `budget set`, `add`, and `summary --month` overspending alert output.
  - Verified `git status` and repository hygiene (zero `.env`, secret, or local `.db`/`.csv` artifacts staged).
- **Next Recommended Task**:
  - Add JSON backup export/import support with schema validation and unit/CLI tests to `01-personal-finance-tracker`.

### 2026-12-20 — Portfolio Hub & Project #1: Personal Finance Tracker (v1.0)
- **Repositories**:
  - [`anxhicodes/developer-portfolio`](https://github.com/anxhicodes/developer-portfolio) — Created central portfolio hub with 4-level roadmap, engineering standards, `.gitignore`, MIT `LICENSE`, and `DAILY_PROGRESS.md`.
  - [`anxhicodes/software-development-projects`](https://github.com/anxhicodes/software-development-projects) — Created first domain repository and built Project #1 (`01-personal-finance-tracker`).
- **What Was Built**:
  - Layered Python 3.13 + SQLite CLI application (`models.py`, `database.py`, `service.py`, `cli.py`).
  - Exact monetary arithmetic stored in integer cents (`amount_cents`) via `decimal.Decimal` validation.
  - Supports `add`, `list` (with type/category/month/limit filters), `summary` (all-time & monthly category breakdown), `export` (UTF-8 CSV), and `delete`.
  - Full English README with architecture diagram, setup steps, CLI examples, and testing commands.
- **Verification**:
  - Ran `PYTHONPATH=src python3 -m unittest discover -s tests -v`: **18/18 tests passed** (`0.054s`).
  - End-to-end CLI smoke test verified against a temporary SQLite database.
  - Checked repository status and confirmed zero committed secrets, `.env` files, or local database artifacts.
- **Next Recommended Task**:
  - Add per-category monthly budget limits and overspending alerts to `01-personal-finance-tracker`, with unit and CLI tests.
