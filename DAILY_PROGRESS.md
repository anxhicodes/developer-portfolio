# Daily Engineering Progress Log

This log records real, verified engineering work completed across the portfolio. Every entry corresponds to tested code, documentation, or infrastructure pushed to GitHub.

---

## Backlog & Next Priority Tasks

1. **Software Development (`software-development-projects`) — Project #1 (`01-personal-finance-tracker`)**:
   - Add monthly budget limits per category with overspending alerts in `summary` output and unit tests.
   - Add JSON export/import backup support with input validation and test coverage.
   - Add GitHub Actions CI workflow to run the test suite automatically on every push/PR.
2. **Data Science (`python-data-science`)**:
   - Initialize repository only after Project #1 reaches full polish (budget limits + CI + backup export).

---

## Log Entries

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
