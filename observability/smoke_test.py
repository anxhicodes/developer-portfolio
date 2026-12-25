"""Live container and HTTP observability smoke test runner for the ML & AI stack."""

from __future__ import annotations

import argparse
import base64
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import sys
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

OBSERVABILITY_DIR = Path(__file__).resolve().parent
if str(OBSERVABILITY_DIR) not in sys.path:
    sys.path.insert(0, str(OBSERVABILITY_DIR))

from validate import KNOWN_CHURN_METRICS, KNOWN_RAG_METRICS, KNOWN_TASK_API_METRICS  # noqa: E402

EXPECTED_ALERT_NAMES: frozenset[str] = frozenset(
    {
        "ChurnPredictorDown",
        "ChurnInferenceHighErrorRate",
        "ChurnInferenceHighP95Latency",
        "RagAssistantDown",
        "RagHighAbstentionRate",
        "RagCitationVerificationFailures",
        "RagHighP95Latency",
        "TaskManagementApiDown",
        "TaskApiHighServerErrorRate",
        "TaskApiHighClientErrorRate",
        "TaskApiHighP95Latency",
    }
)

EXPECTED_GRAFANA_DASHBOARD_UIDS: tuple[str, ...] = (
    "ml-ai-serving-overview",
    "task-management-api-overview",
)

_PROM_LINE_RE = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{[^}]*\})?\s+[-+]?[0-9.eE+-]+$")

SAMPLE_CHURN_RECORD: dict[str, Any] = {
    "customer_id": "SMOKE-0001",
    "tenure_months": 14,
    "monthly_charges": 84.50,
    "total_charges": 1183.00,
    "support_tickets_90d": 3,
    "avg_weekly_usage_hours": 8.5,
    "late_payments_12m": 1,
    "contract_type": "month_to_month",
    "payment_method": "electronic_check",
    "subscription_tier": "standard",
    "has_tech_support": "no",
}

SAMPLE_RAG_QUESTION = "How are schema migrations kept idempotent and ordered?"


@dataclass(frozen=True)
class SmokeTestReport:
    """Structured summary produced by a live observability smoke test run."""

    status: str
    churn_prediction_label: int
    churn_batch_count: int
    rag_grounded: bool
    rag_citation_valid: bool
    task_api_tasks_total: int
    churn_metrics_count: int
    rag_metrics_count: int
    task_api_metrics_count: int
    prometheus_targets_up: list[str]
    prometheus_alerts_loaded: list[str]
    grafana_dashboard_uid: str
    grafana_dashboards_verified: list[str]


_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1", "0.0.0.0"})


def _open_url(req: urllib.request.Request, *, timeout: float) -> Any:
    """Open a URL, bypassing ambient HTTP proxies for loopback targets."""
    host = (urllib.parse.urlsplit(req.full_url).hostname or "").lower()
    if host in _LOOPBACK_HOSTS:
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def _http_request(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout_seconds: float = 5.0,
) -> tuple[int, str]:
    """Perform an HTTP request and return (status_code, decoded_body)."""
    req_headers = dict(headers or {})
    data: bytes | None = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, method=method, headers=req_headers)
    try:
        with _open_url(req, timeout=timeout_seconds) as resp:
            return int(resp.status), resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} from {method} {url}: {body}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"Request failed for {method} {url}: {exc}") from exc


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout_seconds: float = 5.0,
) -> dict[str, Any]:
    """Perform an HTTP request and parse a JSON object response."""
    status_code, raw_body = _http_request(
        url,
        method=method,
        payload=payload,
        headers=headers,
        timeout_seconds=timeout_seconds,
    )
    if not (200 <= status_code < 300):
        raise RuntimeError(f"Unexpected HTTP {status_code} from {method} {url}.")
    decoded = json.loads(raw_body)
    if not isinstance(decoded, dict):
        raise RuntimeError(f"Expected JSON object from {method} {url}, got {type(decoded).__name__}.")
    return decoded


def parse_prometheus_metrics(prom_text: str) -> set[str]:
    """Extract emitted Prometheus sample metric names from text exposition output."""
    names: set[str] = set()
    for raw_line in prom_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _PROM_LINE_RE.match(line)
        if match:
            names.add(match.group(1))
    return names


def wait_for_http_ready(
    url: str,
    *,
    timeout_seconds: float = 60.0,
    poll_interval: float = 2.0,
) -> str:
    """Poll an HTTP readiness endpoint until it returns HTTP 200 or raise TimeoutError."""
    deadline = time.monotonic() + timeout_seconds
    last_error = "no attempts executed"
    while True:
        try:
            status_code, body = _http_request(url, timeout_seconds=min(5.0, max(1.0, poll_interval)))
            if status_code == 200:
                return body
            last_error = f"HTTP {status_code}"
        except RuntimeError as exc:
            last_error = str(exc)
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timed out waiting for {url} after {timeout_seconds}s: {last_error}")
        time.sleep(poll_interval)


def exercise_churn_api(base_url: str) -> tuple[int, int, set[str]]:
    """Send single/batch inference requests and verify Prometheus /metrics samples."""
    root = base_url.rstrip("/")
    single = _http_json(f"{root}/predict", method="POST", payload={"record": SAMPLE_CHURN_RECORD})
    prediction = single.get("prediction") or {}
    if "predicted_churn" not in prediction or "churn_probability" not in prediction:
        raise RuntimeError(f"Unexpected /predict response structure: {single}")

    batch = _http_json(
        f"{root}/predict/batch",
        method="POST",
        payload={"records": [SAMPLE_CHURN_RECORD, {**SAMPLE_CHURN_RECORD, "customer_id": "SMOKE-0002"}]},
    )
    batch_count = int(batch.get("count", 0))
    if batch_count != 2:
        raise RuntimeError(f"Expected /predict/batch count=2, got {batch}")

    status_code, prom_text = _http_request(f"{root}/metrics")
    if status_code != 200:
        raise RuntimeError(f"Unexpected HTTP {status_code} from {root}/metrics")
    emitted = parse_prometheus_metrics(prom_text)
    missing = set(KNOWN_CHURN_METRICS) - emitted
    if missing:
        raise RuntimeError(f"Churn API /metrics missing expected metrics: {sorted(missing)}")
    return int(prediction["predicted_churn"]), batch_count, emitted


def exercise_rag_api(base_url: str) -> tuple[bool, bool, set[str]]:
    """Send /retrieve and /ask requests and verify Prometheus /metrics samples."""
    root = base_url.rstrip("/")
    retrieve = _http_json(
        f"{root}/retrieve",
        method="POST",
        payload={"question": SAMPLE_RAG_QUESTION, "top_k": 3, "retrieval_mode": "rrf"},
    )
    if not retrieve.get("chunks"):
        raise RuntimeError(f"Expected non-empty chunks from /retrieve, got: {retrieve}")

    ask = _http_json(
        f"{root}/ask",
        method="POST",
        payload={"question": SAMPLE_RAG_QUESTION, "top_k": 4, "retrieval_mode": "rrf"},
    )
    grounded = bool(ask.get("grounded"))
    citation_valid = bool((ask.get("citation_verification") or {}).get("valid"))
    if not grounded or not citation_valid:
        raise RuntimeError(f"Expected grounded, citation-verified /ask response, got: {ask}")

    status_code, prom_text = _http_request(f"{root}/metrics")
    if status_code != 200:
        raise RuntimeError(f"Unexpected HTTP {status_code} from {root}/metrics")
    emitted = parse_prometheus_metrics(prom_text)
    missing = set(KNOWN_RAG_METRICS) - emitted
    if missing:
        raise RuntimeError(f"RAG API /metrics missing expected metrics: {sorted(missing)}")
    return grounded, citation_valid, emitted


def exercise_task_api(base_url: str) -> tuple[int, set[str]]:
    """Exercise Task Management API endpoints and verify Prometheus /metrics samples."""
    root = base_url.rstrip("/")
    suffix = int(time.time() * 1000)
    project = _http_json(
        f"{root}/api/v1/projects",
        method="POST",
        payload={
            "name": f"Observability Smoke {suffix}",
            "description": "Smoke test project for Prometheus scraping",
        },
    )
    project_id = project.get("id")
    if not isinstance(project_id, int):
        raise RuntimeError(f"Unexpected project creation payload: {project}")

    task = _http_json(
        f"{root}/api/v1/tasks",
        method="POST",
        payload={
            "title": "Verify task API metrics",
            "project_id": project_id,
            "priority": "high",
            "tags": ["observability"],
        },
    )
    task_id = task.get("id")
    if not isinstance(task_id, int):
        raise RuntimeError(f"Unexpected task creation payload: {task}")

    _ = _http_json(
        f"{root}/api/v1/tasks/{task_id}/comments",
        method="POST",
        payload={"author": "smoke-test", "body": "Checking task_api_* metrics"},
    )
    stats = _http_json(f"{root}/api/v1/tasks/stats")
    total_tasks = int(stats.get("total_tasks", 0))
    if total_tasks < 1:
        raise RuntimeError(f"Expected at least 1 task in /api/v1/tasks/stats, got: {stats}")

    status_code, prom_text = _http_request(f"{root}/metrics")
    if status_code != 200:
        raise RuntimeError(f"Unexpected HTTP {status_code} from {root}/metrics")
    emitted = parse_prometheus_metrics(prom_text)
    missing = set(KNOWN_TASK_API_METRICS) - emitted
    if missing:
        raise RuntimeError(f"Task API /metrics missing expected metrics: {sorted(missing)}")
    return total_tasks, emitted


def verify_prometheus_targets_and_rules(
    base_url: str,
    *,
    timeout_seconds: float = 45.0,
    poll_interval: float = 2.0,
) -> tuple[list[str], list[str]]:
    """Wait until required Prometheus scrape jobs are UP and confirm all alert rules are loaded."""
    root = base_url.rstrip("/")
    required_jobs = {"churn-predictor", "document-rag-assistant", "task-management-api"}
    deadline = time.monotonic() + timeout_seconds
    up_jobs: list[str] = []

    while True:
        payload = _http_json(f"{root}/api/v1/targets")
        active = (payload.get("data") or {}).get("activeTargets") or []
        job_health = {
            str((item.get("labels") or {}).get("job", "")): str(item.get("health", "")).lower()
            for item in active
            if isinstance(item, dict)
        }
        up_jobs = sorted(job for job, health in job_health.items() if health == "up")
        if required_jobs.issubset(set(up_jobs)):
            break
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Prometheus targets {sorted(required_jobs)} did not all report 'up' within {timeout_seconds}s: {job_health}"
            )
        time.sleep(poll_interval)

    rules_payload = _http_json(f"{root}/api/v1/rules")
    groups = (rules_payload.get("data") or {}).get("groups") or []
    loaded_alerts = sorted(
        {
            str(rule.get("name"))
            for group in groups
            if isinstance(group, dict)
            for rule in (group.get("rules") or [])
            if isinstance(rule, dict) and rule.get("type") == "alerting" and rule.get("name")
        }
    )
    missing_alerts = set(EXPECTED_ALERT_NAMES) - set(loaded_alerts)
    if missing_alerts:
        raise RuntimeError(f"Prometheus missing expected alert rules: {sorted(missing_alerts)}")
    return up_jobs, loaded_alerts


def verify_grafana_provisioning(
    base_url: str,
    *,
    username: str = "admin",
    password: str = "changeme",
) -> list[str]:
    """Verify Grafana Prometheus datasource and all provisioned portfolio dashboards."""
    root = base_url.rstrip("/")
    token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    headers = {"Authorization": f"Basic {token}"}

    ds = _http_json(f"{root}/api/datasources/uid/prometheus", headers=headers)
    if ds.get("type") != "prometheus":
        raise RuntimeError(f"Unexpected Grafana datasource payload: {ds}")

    verified_uids: list[str] = []
    for expected_uid in EXPECTED_GRAFANA_DASHBOARD_UIDS:
        dash_payload = _http_json(f"{root}/api/dashboards/uid/{expected_uid}", headers=headers)
        dashboard = dash_payload.get("dashboard") or {}
        uid = str(dashboard.get("uid", ""))
        if uid != expected_uid:
            raise RuntimeError(f"Unexpected Grafana dashboard payload for {expected_uid}: {dash_payload}")
        verified_uids.append(uid)
    return verified_uids


def run_smoke_test(
    *,
    churn_url: str = "http://127.0.0.1:8001",
    rag_url: str = "http://127.0.0.1:8002",
    task_url: str = "http://127.0.0.1:8003",
    prometheus_url: str = "http://127.0.0.1:9090",
    grafana_url: str = "http://127.0.0.1:3000",
    grafana_user: str = "admin",
    grafana_password: str = "changeme",
    timeout_seconds: float = 90.0,
) -> SmokeTestReport:
    """Execute end-to-end live readiness, traffic, Prometheus scrape, and Grafana checks."""
    wait_for_http_ready(f"{churn_url.rstrip('/')}/ready", timeout_seconds=timeout_seconds)
    wait_for_http_ready(f"{rag_url.rstrip('/')}/ready", timeout_seconds=timeout_seconds)
    wait_for_http_ready(f"{task_url.rstrip('/')}/health", timeout_seconds=timeout_seconds)
    wait_for_http_ready(f"{prometheus_url.rstrip('/')}/-/healthy", timeout_seconds=timeout_seconds)
    wait_for_http_ready(f"{grafana_url.rstrip('/')}/api/health", timeout_seconds=timeout_seconds)

    churn_label, batch_count, churn_metrics = exercise_churn_api(churn_url)
    rag_grounded, rag_citation_valid, rag_metrics = exercise_rag_api(rag_url)
    task_total, task_metrics = exercise_task_api(task_url)
    targets_up, alerts_loaded = verify_prometheus_targets_and_rules(
        prometheus_url,
        timeout_seconds=min(45.0, timeout_seconds),
    )
    dashboard_uids = verify_grafana_provisioning(
        grafana_url,
        username=grafana_user,
        password=grafana_password,
    )

    return SmokeTestReport(
        status="ok",
        churn_prediction_label=churn_label,
        churn_batch_count=batch_count,
        rag_grounded=rag_grounded,
        rag_citation_valid=rag_citation_valid,
        task_api_tasks_total=task_total,
        churn_metrics_count=len(churn_metrics),
        rag_metrics_count=len(rag_metrics),
        task_api_metrics_count=len(task_metrics),
        prometheus_targets_up=targets_up,
        prometheus_alerts_loaded=alerts_loaded,
        grafana_dashboard_uid=dashboard_uids[0],
        grafana_dashboards_verified=dashboard_uids,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for the live observability smoke test."""
    parser = argparse.ArgumentParser(
        description="Verify live churn-api, rag-api, task-api, Prometheus, and Grafana observability endpoints."
    )
    parser.add_argument("--churn-url", default="http://127.0.0.1:8001")
    parser.add_argument("--rag-url", default="http://127.0.0.1:8002")
    parser.add_argument("--task-url", default="http://127.0.0.1:8003")
    parser.add_argument("--prometheus-url", default="http://127.0.0.1:9090")
    parser.add_argument("--grafana-url", default="http://127.0.0.1:3000")
    parser.add_argument(
        "--grafana-user",
        default=os.getenv("GRAFANA_ADMIN_USER", "admin"),
    )
    parser.add_argument(
        "--grafana-password",
        default=os.getenv("GRAFANA_ADMIN_PASSWORD", "changeme"),
    )
    parser.add_argument("--timeout-seconds", type=float, default=90.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint executing the live smoke test and printing a JSON summary."""
    args = build_parser().parse_args(argv)
    report = run_smoke_test(
        churn_url=args.churn_url,
        rag_url=args.rag_url,
        task_url=args.task_url,
        prometheus_url=args.prometheus_url,
        grafana_url=args.grafana_url,
        grafana_user=args.grafana_user,
        grafana_password=args.grafana_password,
        timeout_seconds=args.timeout_seconds,
    )
    print(json.dumps(asdict(report), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
