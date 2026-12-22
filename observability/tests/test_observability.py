"""Unit and contract tests for the Prometheus and Grafana observability bundle."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

OBSERVABILITY_DIR = Path(__file__).resolve().parents[1]
PORTFOLIO_ROOT = OBSERVABILITY_DIR.parent
WORKSPACE_ROOT = PORTFOLIO_ROOT.parent

if str(OBSERVABILITY_DIR) not in sys.path:
    sys.path.insert(0, str(OBSERVABILITY_DIR))

from validate import (  # noqa: E402
    KNOWN_CHURN_METRICS,
    KNOWN_RAG_METRICS,
    KNOWN_TASK_API_METRICS,
    extract_promql_metrics,
    validate_alerts,
    validate_grafana_dashboard,
    validate_observability_bundle,
)

_PROM_LINE_RE = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{[^}]*\})?\s+[-+]?[0-9.eE+-]+$")


def _parse_metric_names(prom_text: str) -> set[str]:
    """Extract emitted Prometheus metric sample names from text exposition output."""
    names: set[str] = set()
    for raw_line in prom_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _PROM_LINE_RE.match(line)
        if match:
            names.add(match.group(1))
    return names


class ObservabilityBundleTests(unittest.TestCase):
    """Validate Prometheus, Compose, alert rules, and Grafana dashboard definitions."""

    def test_full_observability_bundle_validates(self) -> None:
        summary = validate_observability_bundle(OBSERVABILITY_DIR)
        self.assertEqual(summary["prometheus_jobs"], 4)
        self.assertEqual(summary["prometheus_host_jobs"], 4)
        self.assertGreaterEqual(summary["alert_metrics_checked"], 10)
        self.assertEqual(summary["dashboards_checked"], 2)
        self.assertGreaterEqual(summary["dashboard_metrics_checked"], 30)

    def test_dashboard_covers_both_churn_and_rag_metrics(self) -> None:
        referenced = set(
            validate_grafana_dashboard(
                OBSERVABILITY_DIR / "grafana" / "dashboards" / "ml-ai-serving.json"
            )
        )
        self.assertTrue(referenced & KNOWN_CHURN_METRICS)
        self.assertTrue(referenced & KNOWN_RAG_METRICS)
        self.assertIn("up", referenced)

    def test_task_api_dashboard_covers_task_api_metrics(self) -> None:
        referenced = set(
            validate_grafana_dashboard(
                OBSERVABILITY_DIR / "grafana" / "dashboards" / "task-management-api.json"
            )
        )
        self.assertTrue(KNOWN_TASK_API_METRICS.issuperset(referenced - {"up"}))
        self.assertIn("task_api_http_requests_total", referenced)
        self.assertIn("task_api_request_duration_ms_bucket", referenced)
        self.assertIn("task_api_errors_total", referenced)
        self.assertIn("task_api_tasks_total", referenced)
        self.assertIn("up", referenced)

    def test_alerts_cover_all_monitored_services(self) -> None:
        referenced = set(validate_alerts(OBSERVABILITY_DIR / "prometheus" / "alerts.yml"))
        self.assertIn("churn_inference_errors_total", referenced)
        self.assertIn("churn_inference_request_duration_ms_bucket", referenced)
        self.assertIn("rag_answers_total", referenced)
        self.assertIn("rag_citation_verifications_total", referenced)
        self.assertIn("rag_request_duration_ms_bucket", referenced)
        self.assertIn("task_api_errors_total", referenced)
        self.assertIn("task_api_request_duration_ms_bucket", referenced)

    def test_promql_extractor_rejects_unbalanced_expressions(self) -> None:
        with self.assertRaises(ValueError):
            extract_promql_metrics("sum(rate(churn_http_requests_total[1m])")
        with self.assertRaises(ValueError):
            extract_promql_metrics('up{job="churn-predictor"')

    def test_live_metrics_registries_match_observability_contract_when_present(self) -> None:
        churn_src = WORKSPACE_ROOT / "machine-learning-projects" / "01-customer-churn-predictor" / "src"
        rag_src = WORKSPACE_ROOT / "artificial-intelligence-projects" / "01-document-rag-assistant" / "src"
        if not (churn_src.exists() and rag_src.exists()):
            self.skipTest("Sibling ML/AI repositories are not checked out alongside developer-portfolio.")

        churn_metrics_path = churn_src / "churn_predictor" / "metrics.py"
        churn_spec = importlib.util.spec_from_file_location("churn_metrics_live", churn_metrics_path)
        self.assertIsNotNone(churn_spec)
        self.assertIsNotNone(churn_spec.loader)
        churn_module = importlib.util.module_from_spec(churn_spec)
        churn_spec.loader.exec_module(churn_module)
        InferenceMetricsRegistry = churn_module.InferenceMetricsRegistry

        sys.path.insert(0, str(rag_src))
        from rag_assistant.metrics import RagMetricsRegistry

        churn_metrics = InferenceMetricsRegistry()
        churn_metrics.record_request(method="POST", path="/predict", status_code=200, latency_ms=12.4)
        churn_metrics.record_predictions(
            [{"predicted_churn": 1, "risk_tier": "high", "churn_probability": 0.82}],
            is_batch=True,
        )
        churn_emitted = _parse_metric_names(
            churn_metrics.render_prometheus(model_name="hist_gradient_boosting")
        )
        self.assertEqual(churn_emitted, set(KNOWN_CHURN_METRICS))

        rag_metrics = RagMetricsRegistry()
        rag_metrics.record_request(method="POST", path="/ask", status_code=200, latency_ms=18.2)
        rag_metrics.record_retrieval(retrieval_mode="rrf", multi_hop=True, chunk_count=3)
        rag_emitted = _parse_metric_names(
            rag_metrics.render_prometheus(index_documents=5, index_chunks=24)
        )
        self.assertEqual(rag_emitted, set(KNOWN_RAG_METRICS))

        dashboard_path = OBSERVABILITY_DIR / "grafana" / "dashboards" / "ml-ai-serving.json"
        dashboard = json.loads(dashboard_path.read_text(encoding="utf-8"))
        self.assertEqual(dashboard["uid"], "ml-ai-serving-overview")

    def test_live_task_api_registry_matches_observability_contract_when_present(self) -> None:
        task_metrics_path = (
            WORKSPACE_ROOT
            / "software-development-projects"
            / "02-task-management-api"
            / "src"
            / "task_api"
            / "metrics.py"
        )
        if not task_metrics_path.exists():
            self.skipTest("Sibling software-development-projects repository is not checked out.")

        task_spec = importlib.util.spec_from_file_location("task_api_metrics_live", task_metrics_path)
        self.assertIsNotNone(task_spec)
        self.assertIsNotNone(task_spec.loader)
        task_module = importlib.util.module_from_spec(task_spec)
        task_spec.loader.exec_module(task_module)
        ApiMetricsRegistry = task_module.ApiMetricsRegistry

        registry = ApiMetricsRegistry()
        registry.record_request(method="POST", path="/api/v1/tasks", status_code=201, latency_ms=14.2)
        emitted = _parse_metric_names(
            registry.render_prometheus(
                {
                    "projects_active": 1,
                    "projects_archived": 0,
                    "tasks_by_status": {"todo": 2, "in_progress": 1, "blocked": 0, "done": 1},
                    "overdue_tasks": 1,
                    "tags_total": 3,
                    "comments_total": 2,
                }
            )
        )
        self.assertEqual(emitted, set(KNOWN_TASK_API_METRICS))

        task_dashboard_path = OBSERVABILITY_DIR / "grafana" / "dashboards" / "task-management-api.json"
        task_dashboard = json.loads(task_dashboard_path.read_text(encoding="utf-8"))
        self.assertEqual(task_dashboard["uid"], "task-management-api-overview")


if __name__ == "__main__":
    unittest.main()
