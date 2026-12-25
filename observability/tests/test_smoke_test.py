"""Unit and local HTTP integration tests for the observability smoke_test runner."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

OBSERVABILITY_DIR = Path(__file__).resolve().parents[1]
if str(OBSERVABILITY_DIR) not in sys.path:
    sys.path.insert(0, str(OBSERVABILITY_DIR))

from smoke_test import (  # noqa: E402
    EXPECTED_ALERT_NAMES,
    parse_prometheus_metrics,
    run_smoke_test,
    verify_prometheus_targets_and_rules,
    wait_for_http_ready,
)
from validate import (  # noqa: E402
    KNOWN_CHURN_METRICS,
    KNOWN_RAG_METRICS,
    KNOWN_TASK_API_METRICS,
)


def _prom_payload(metric_names: frozenset[str]) -> str:
    return "\n".join(f"{name} 1" for name in sorted(metric_names)) + "\n"


def _make_stub_handler(state: dict[str, int]):
    class StubHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def _send_json(self, status_code: int, payload: dict[str, object]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path in {"/ready", "/-/healthy"}:
                self._send_json(HTTPStatus.OK, {"status": "ok"})
            elif self.path == "/api/health":
                self._send_json(HTTPStatus.OK, {"database": "ok"})
            elif self.path == "/churn/metrics":
                text = _prom_payload(KNOWN_CHURN_METRICS).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/plain; version=0.0.4")
                self.send_header("Content-Length", str(len(text)))
                self.end_headers()
                self.wfile.write(text)
            elif self.path == "/rag/metrics":
                text = _prom_payload(KNOWN_RAG_METRICS).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/plain; version=0.0.4")
                self.send_header("Content-Length", str(len(text)))
                self.end_headers()
                self.wfile.write(text)
            elif self.path == "/api/v1/targets":
                state["targets_calls"] += 1
                health = "unknown" if state["targets_calls"] == 1 else "up"
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "success",
                        "data": {
                            "activeTargets": [
                                {"labels": {"job": "prometheus"}, "health": "up"},
                                {"labels": {"job": "churn-predictor"}, "health": health},
                                {"labels": {"job": "document-rag-assistant"}, "health": "up"},
                                {"labels": {"job": "task-management-api"}, "health": "up"},
                            ]
                        },
                    },
                )
            elif self.path == "/api/v1/rules":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "success",
                        "data": {
                            "groups": [
                                {
                                    "name": "all",
                                    "rules": [
                                        {"name": name, "type": "alerting"}
                                        for name in sorted(EXPECTED_ALERT_NAMES)
                                    ],
                                }
                            ]
                        },
                    },
                )
            elif self.path == "/api/datasources/uid/prometheus":
                self._send_json(HTTPStatus.OK, {"uid": "prometheus", "type": "prometheus"})
            elif self.path == "/api/dashboards/uid/ml-ai-serving-overview":
                self._send_json(
                    HTTPStatus.OK,
                    {"dashboard": {"uid": "ml-ai-serving-overview"}},
                )
            elif self.path == "/api/dashboards/uid/task-management-api-overview":
                self._send_json(
                    HTTPStatus.OK,
                    {"dashboard": {"uid": "task-management-api-overview"}},
                )
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": self.path})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            _ = self.rfile.read(length)
            if self.path == "/predict":
                self._send_json(
                    HTTPStatus.OK,
                    {"prediction": {"predicted_churn": 1, "churn_probability": 0.78}},
                )
            elif self.path == "/predict/batch":
                self._send_json(HTTPStatus.OK, {"count": 2})
            elif self.path == "/retrieve":
                self._send_json(HTTPStatus.OK, {"chunks": [{"chunk_id": "c1"}]})
            elif self.path == "/ask":
                self._send_json(
                    HTTPStatus.OK,
                    {"grounded": True, "citation_verification": {"valid": True}},
                )
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": self.path})

    return StubHandler


class SmokeTestRunnerTests(unittest.TestCase):
    """Validate smoke_test helpers against live local ThreadingHTTPServer stubs."""

    def test_parse_prometheus_metrics_ignores_comments_and_blank_lines(self) -> None:
        raw = "\n# HELP up Scrape target status\n# TYPE up gauge\nup{job=\"churn\"} 1\n"
        self.assertEqual(parse_prometheus_metrics(raw), {"up"})

    def test_end_to_end_smoke_test_against_http_stubs(self) -> None:
        state = {"targets_calls": 0}
        server = ThreadingHTTPServer(("127.0.0.1", 0), _make_stub_handler(state))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{server.server_port}"
            churn_base = base
            # Mount /churn/metrics vs /rag/metrics by wrapping paths cleanly via sub-routers:
            # Instead, verify wait_for_http_ready & Prometheus target polling directly,
            # and verify full run_smoke_test with dedicated churn & rag stub servers.
            wait_for_http_ready(f"{base}/ready", timeout_seconds=5.0, poll_interval=0.1)
            up_jobs, loaded_alerts = verify_prometheus_targets_and_rules(
                base,
                timeout_seconds=5.0,
                poll_interval=0.05,
            )
            self.assertEqual(
                up_jobs,
                [
                    "churn-predictor",
                    "document-rag-assistant",
                    "prometheus",
                    "task-management-api",
                ],
            )
            self.assertEqual(set(loaded_alerts), set(EXPECTED_ALERT_NAMES))
            self.assertGreaterEqual(state["targets_calls"], 2)
        finally:
            server.shutdown()
            server.server_close()

    def test_run_smoke_test_orchestrates_all_five_services(self) -> None:
        class ChurnStub(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/ready":
                    body = b'{"status": "ok"}'
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/metrics":
                    body = _prom_payload(KNOWN_CHURN_METRICS).encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/plain; version=0.0.4")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            def do_POST(self) -> None:
                _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                if self.path == "/predict":
                    body = b'{"prediction": {"predicted_churn": 0, "churn_probability": 0.21}}'
                else:
                    body = b'{"count": 2}'
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        class RagStub(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/ready":
                    body = b'{"status": "ok"}'
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/metrics":
                    body = _prom_payload(KNOWN_RAG_METRICS).encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/plain; version=0.0.4")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            def do_POST(self) -> None:
                _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                if self.path == "/retrieve":
                    body = b'{"chunks": [{"chunk_id": "c1"}]}'
                else:
                    body = b'{"grounded": true, "citation_verification": {"valid": true}}'
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        class TaskApiStub(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/health":
                    body = b'{"status": "ok", "database": "sqlite", "applied_migrations": ["001"]}'
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/api/v1/tasks/stats":
                    body = b'{"total_tasks": 1}'
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/metrics":
                    body = _prom_payload(KNOWN_TASK_API_METRICS).encode("utf-8")
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "text/plain; version=0.0.4")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            def do_POST(self) -> None:
                _ = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                if self.path == "/api/v1/projects":
                    body = b'{"id": 1, "name": "Smoke"}'
                elif self.path == "/api/v1/tasks":
                    body = b'{"id": 10, "title": "Verify"}'
                else:
                    body = b'{"id": 100, "task_id": 10}'
                self.send_response(HTTPStatus.CREATED)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        prom_state = {"targets_calls": 1}
        churn_srv = ThreadingHTTPServer(("127.0.0.1", 0), ChurnStub)
        rag_srv = ThreadingHTTPServer(("127.0.0.1", 0), RagStub)
        task_srv = ThreadingHTTPServer(("127.0.0.1", 0), TaskApiStub)
        obs_srv = ThreadingHTTPServer(("127.0.0.1", 0), _make_stub_handler(prom_state))
        servers = [churn_srv, rag_srv, task_srv, obs_srv]
        for srv in servers:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            report = run_smoke_test(
                churn_url=f"http://127.0.0.1:{churn_srv.server_port}",
                rag_url=f"http://127.0.0.1:{rag_srv.server_port}",
                task_url=f"http://127.0.0.1:{task_srv.server_port}",
                prometheus_url=f"http://127.0.0.1:{obs_srv.server_port}",
                grafana_url=f"http://127.0.0.1:{obs_srv.server_port}",
                timeout_seconds=5.0,
            )
            self.assertEqual(report.status, "ok")
            self.assertEqual(report.churn_prediction_label, 0)
            self.assertEqual(report.churn_batch_count, 2)
            self.assertTrue(report.rag_grounded)
            self.assertTrue(report.rag_citation_valid)
            self.assertEqual(report.task_api_tasks_total, 1)
            self.assertEqual(report.churn_metrics_count, len(KNOWN_CHURN_METRICS))
            self.assertEqual(report.rag_metrics_count, len(KNOWN_RAG_METRICS))
            self.assertEqual(report.task_api_metrics_count, len(KNOWN_TASK_API_METRICS))
            self.assertEqual(report.grafana_dashboard_uid, "ml-ai-serving-overview")
            self.assertEqual(
                report.grafana_dashboards_verified,
                ["ml-ai-serving-overview", "task-management-api-overview"],
            )
        finally:
            for srv in servers:
                srv.shutdown()
                srv.server_close()

    def test_wait_for_http_ready_times_out_on_unreachable_port(self) -> None:
        with self.assertRaises(TimeoutError):
            wait_for_http_ready(
                "http://127.0.0.1:1/ready",
                timeout_seconds=0.2,
                poll_interval=0.05,
            )

    def test_loopback_requests_bypass_ambient_http_proxy(self) -> None:
        state = {"targets_calls": 0}
        server = ThreadingHTTPServer(("127.0.0.1", 0), _make_stub_handler(state))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with patch.dict(os.environ, {"HTTP_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""}):
                body = wait_for_http_ready(
                    f"http://127.0.0.1:{server.server_port}/ready",
                    timeout_seconds=2.0,
                    poll_interval=0.05,
                )
                self.assertEqual(json.loads(body), {"status": "ok"})
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
