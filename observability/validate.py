"""Offline validator for Prometheus, Alertmanager rules, Compose, and Grafana configs."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any

import yaml

OBSERVABILITY_DIR = Path(__file__).resolve().parent

PROMQL_KEYWORDS = frozenset(
    {
        "up",
        "sum",
        "rate",
        "increase",
        "histogram_quantile",
        "by",
        "without",
        "clamp_min",
        "clamp_max",
        "avg",
        "min",
        "max",
        "count",
        "le",
        "job",
        "path",
        "status",
        "label",
        "tier",
        "kind",
        "endpoint",
        "retrieval_mode",
        "grounded",
        "valid",
        "mode",
        "model",
    }
)

KNOWN_CHURN_METRICS = frozenset(
    {
        "churn_service_uptime_seconds",
        "churn_http_requests_total",
        "churn_predictions_total",
        "churn_risk_tier_predictions_total",
        "churn_predicted_probability_mean",
        "churn_batch_requests_total",
        "churn_inference_errors_total",
        "churn_inference_request_duration_ms_bucket",
        "churn_inference_request_duration_ms_sum",
        "churn_inference_request_duration_ms_count",
    }
)

KNOWN_RAG_METRICS = frozenset(
    {
        "rag_service_uptime_seconds",
        "rag_index_documents",
        "rag_index_chunks",
        "rag_http_requests_total",
        "rag_queries_total",
        "rag_multi_hop_queries_total",
        "rag_retrieved_chunks_total",
        "rag_answers_total",
        "rag_citation_verifications_total",
        "rag_synthesis_mode_total",
        "rag_answer_confidence_mean",
        "rag_errors_total",
        "rag_request_duration_ms_bucket",
        "rag_request_duration_ms_sum",
        "rag_request_duration_ms_count",
    }
)

KNOWN_TASK_API_METRICS = frozenset(
    {
        "task_api_uptime_seconds",
        "task_api_http_requests_total",
        "task_api_request_duration_ms_bucket",
        "task_api_request_duration_ms_sum",
        "task_api_request_duration_ms_count",
        "task_api_errors_total",
        "task_api_projects_total",
        "task_api_tasks_total",
        "task_api_overdue_tasks",
        "task_api_tags_total",
        "task_api_comments_total",
    }
)

KNOWN_METRICS = (
    KNOWN_CHURN_METRICS | KNOWN_RAG_METRICS | KNOWN_TASK_API_METRICS | frozenset({"up"})
)

REQUIRED_SCRAPE_JOBS: tuple[str, ...] = (
    "prometheus",
    "churn-predictor",
    "document-rag-assistant",
    "task-management-api",
)

REQUIRED_DASHBOARDS: tuple[str, ...] = (
    "ml-ai-serving.json",
    "task-management-api.json",
)

_METRIC_NAME_RE = re.compile(r"\b(?:churn|rag|task_api)_[a-z0-9_]+\b|\bup\b")
_BRACKET_PAIRS = {"(": ")", "[": "]", "{": "}"}


def load_yaml(path: Path) -> dict[str, Any]:
    """Load and parse a YAML mapping file."""
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}, got {type(data).__name__}.")
    return data


def check_balanced_delimiters(expr: str) -> None:
    """Verify balanced parentheses, brackets, braces, and double quotes in PromQL."""
    stack: list[str] = []
    in_quotes = False
    escaped = False
    for ch in expr:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quotes:
            escaped = True
            continue
        if ch == '"':
            in_quotes = not in_quotes
            continue
        if in_quotes:
            continue
        if ch in _BRACKET_PAIRS:
            stack.append(_BRACKET_PAIRS[ch])
        elif ch in _BRACKET_PAIRS.values():
            if not stack or stack.pop() != ch:
                raise ValueError(f"Unbalanced delimiter '{ch}' in PromQL expression: {expr}")
    if in_quotes:
        raise ValueError(f"Unterminated string literal in PromQL expression: {expr}")
    if stack:
        raise ValueError(f"Unclosed delimiters {stack} in PromQL expression: {expr}")


def extract_promql_metrics(expr: str) -> set[str]:
    """Extract metric names referenced by a PromQL expression."""
    check_balanced_delimiters(expr)
    stripped = re.sub(r'"[^"\\]*(?:\\.[^"\\]*)*"', '""', expr)
    return set(_METRIC_NAME_RE.findall(stripped))


def validate_prometheus_config(path: Path) -> dict[str, Any]:
    """Validate Prometheus scrape configuration structure and expected jobs."""
    config = load_yaml(path)
    if "scrape_configs" not in config or not isinstance(config["scrape_configs"], list):
        raise ValueError(f"Missing 'scrape_configs' list in {path}.")
    if "/etc/prometheus/alerts.yml" not in config.get("rule_files", []):
        raise ValueError(f"Expected '/etc/prometheus/alerts.yml' in rule_files of {path}.")

    jobs = {
        job.get("job_name"): job
        for job in config["scrape_configs"]
        if isinstance(job, dict) and job.get("job_name")
    }
    for required_job in REQUIRED_SCRAPE_JOBS:
        if required_job not in jobs:
            raise ValueError(f"Missing scrape job '{required_job}' in {path}.")
        static_configs = jobs[required_job].get("static_configs", [])
        targets = [
            target
            for entry in static_configs
            if isinstance(entry, dict)
            for target in entry.get("targets", [])
        ]
        if not targets:
            raise ValueError(f"Job '{required_job}' has no static targets in {path}.")
        if required_job != "prometheus" and jobs[required_job].get("metrics_path") != "/metrics":
            raise ValueError(f"Job '{required_job}' must scrape '/metrics' in {path}.")
    return config


def validate_alerts(path: Path, allowed_metrics: frozenset[str] = KNOWN_METRICS) -> list[str]:
    """Validate Prometheus alert rules and return all referenced metric names."""
    data = load_yaml(path)
    groups = data.get("groups")
    if not isinstance(groups, list) or not groups:
        raise ValueError(f"Expected non-empty 'groups' list in {path}.")

    referenced: list[str] = []
    seen_alerts: set[str] = set()
    for group in groups:
        rules = group.get("rules") if isinstance(group, dict) else None
        if not isinstance(rules, list) or not rules:
            raise ValueError(f"Alert group in {path} must define a non-empty 'rules' list.")
        for rule in rules:
            name = rule.get("alert")
            expr = rule.get("expr")
            severity = (rule.get("labels") or {}).get("severity")
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"Alert rule missing 'alert' name in {path}.")
            if name in seen_alerts:
                raise ValueError(f"Duplicate alert name '{name}' in {path}.")
            seen_alerts.add(name)
            if not isinstance(expr, str) or not expr.strip():
                raise ValueError(f"Alert '{name}' missing 'expr' in {path}.")
            if severity not in {"critical", "warning", "info"}:
                raise ValueError(f"Alert '{name}' has invalid severity '{severity}' in {path}.")
            metrics = extract_promql_metrics(expr)
            unknown = metrics - allowed_metrics
            if unknown:
                raise ValueError(
                    f"Alert '{name}' references unknown metrics {sorted(unknown)}."
                )
            referenced.extend(sorted(metrics))
    return referenced


def validate_grafana_dashboard(
    path: Path,
    allowed_metrics: frozenset[str] = KNOWN_METRICS,
) -> list[str]:
    """Validate Grafana dashboard JSON layout, datasource UIDs, and PromQL targets."""
    with path.open("r", encoding="utf-8") as handle:
        dashboard = json.load(handle)

    if not isinstance(dashboard, dict):
        raise ValueError(f"Dashboard {path} must be a JSON object.")
    if dashboard.get("schemaVersion", 0) < 36:
        raise ValueError(f"Dashboard {path} schemaVersion must be >= 36.")
    panels = dashboard.get("panels")
    if not isinstance(panels, list) or not panels:
        raise ValueError(f"Dashboard {path} must define non-empty 'panels'.")

    seen_ids: set[int] = set()
    referenced: list[str] = []
    for panel in panels:
        panel_id = panel.get("id")
        if not isinstance(panel_id, int) or panel_id in seen_ids:
            raise ValueError(f"Invalid or duplicate panel id {panel_id!r} in {path}.")
        seen_ids.add(panel_id)

        grid = panel.get("gridPos") or {}
        x = grid.get("x", -1)
        w = grid.get("w", 0)
        if not (0 <= x < 24 and w > 0 and x + w <= 24):
            raise ValueError(f"Panel {panel_id} has out-of-bounds gridPos {grid} in {path}.")

        if panel.get("type") == "row":
            continue

        ds = panel.get("datasource") or {}
        if ds.get("type") != "prometheus" or ds.get("uid") != "prometheus":
            raise ValueError(f"Panel {panel_id} must use Prometheus datasource uid 'prometheus'.")

        targets = panel.get("targets") or []
        if not targets:
            raise ValueError(f"Panel {panel_id} has no PromQL targets.")
        for target in targets:
            expr = target.get("expr", "")
            if not isinstance(expr, str) or not expr.strip():
                raise ValueError(f"Panel {panel_id} target missing PromQL 'expr'.")
            metrics = extract_promql_metrics(expr)
            if not metrics:
                raise ValueError(
                    f"Panel {panel_id} expression '{expr}' does not reference a known metric."
                )
            unknown = metrics - allowed_metrics
            if unknown:
                raise ValueError(
                    f"Panel {panel_id} references unknown metrics {sorted(unknown)}."
                )
            referenced.extend(sorted(metrics))
    return referenced


def validate_observability_bundle(base_dir: Path = OBSERVABILITY_DIR) -> dict[str, Any]:
    """Validate all Prometheus, Compose, and Grafana provisioning artifacts."""
    prom_docker = validate_prometheus_config(base_dir / "prometheus" / "prometheus.yml")
    prom_host = validate_prometheus_config(base_dir / "prometheus" / "prometheus.host.yml")
    alert_metrics = validate_alerts(base_dir / "prometheus" / "alerts.yml")

    datasource_cfg = load_yaml(
        base_dir / "grafana" / "provisioning" / "datasources" / "prometheus.yml"
    )
    datasources = datasource_cfg.get("datasources") or []
    if not datasources or datasources[0].get("uid") != "prometheus":
        raise ValueError("Grafana datasource provisioning must define uid 'prometheus'.")

    dashboards_cfg = load_yaml(
        base_dir / "grafana" / "provisioning" / "dashboards" / "dashboards.yml"
    )
    if not dashboards_cfg.get("providers"):
        raise ValueError("Grafana dashboard provisioning must define at least one provider.")

    dashboard_metrics: list[str] = []
    for dashboard_name in REQUIRED_DASHBOARDS:
        dashboard_metrics.extend(
            validate_grafana_dashboard(base_dir / "grafana" / "dashboards" / dashboard_name)
        )

    compose_host = load_yaml(base_dir / "docker-compose.yml")
    if set((compose_host.get("services") or {}).keys()) != {"prometheus", "grafana"}:
        raise ValueError("docker-compose.yml must define 'prometheus' and 'grafana' services.")

    compose_full = load_yaml(base_dir / "docker-compose.full.yml")
    expected_full_services = {"churn-api", "rag-api", "task-api", "prometheus", "grafana"}
    if set((compose_full.get("services") or {}).keys()) != expected_full_services:
        raise ValueError(
            f"docker-compose.full.yml must define services {sorted(expected_full_services)}."
        )

    return {
        "prometheus_jobs": len(prom_docker["scrape_configs"]),
        "prometheus_host_jobs": len(prom_host["scrape_configs"]),
        "alert_metrics_checked": len(alert_metrics),
        "dashboards_checked": len(REQUIRED_DASHBOARDS),
        "dashboard_metrics_checked": len(dashboard_metrics),
    }


def main() -> int:
    """CLI entrypoint returning zero when all observability assets are valid."""
    summary = validate_observability_bundle()
    print(json.dumps({"status": "ok", **summary}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
