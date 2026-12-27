"""Local-only JSON API for the synthetic TrainAIR scheduling prototype.

Listens only on 127.0.0.1 and delegates scheduling to the existing
``src/trainair_scheduling.py`` application boundary using the checked-in
synthetic source submission and complete test-only rule fixture. It never
writes rider data, persists requests, deploys, or generates engine plans.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from trainair_scheduling import (  # noqa: E402
    SchedulingValidationError,
    SyntheticSchedulingError,
    run_synthetic_scheduling_mechanics,
)

HOST = "127.0.0.1"
DEFAULT_PORT = 8787
SUBMISSION_FIXTURE = ROOT / "docs" / "engine" / "fixtures" / "onboarding-submission.confirmed.synthetic.json"
RULE_SET_FIXTURE = ROOT / "docs" / "engine" / "rules" / "test-fixtures" / "raise-ftp-8w.complete.test-only.json"
MAX_BODY_BYTES = 256 * 1024


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _assessment_placeholders(rule_set: dict[str, Any]) -> list[dict[str, Any]]:
    """Return only fixture timing/week metadata; never invent dates/durations/protocols."""
    prototype = rule_set["rules"]["prototype"]
    placeholders: list[dict[str, Any]] = []
    for item in prototype.get("assessments", []):
        if item.get("placeholder") is True and item.get("timing") in {"start", "week_8"}:
            placeholders.append({
                "timing": item["timing"],
                "week": 1 if item["timing"] == "start" else 8,
            })
    return placeholders


class SchedulingRequestHandler(BaseHTTPRequestHandler):
    server_version = "TrainAIRLocalScheduling/0.1"
    protocol_version = "HTTP/1.1"

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/health":
            self._send_json(200, {
                "ok": True,
                "service": "trainair-local-scheduling",
                "synthetic_fixture": True,
            })
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/schedule":
            self._send_json(404, {"error": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "invalid_content_length"})
            return
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "request_too_large"})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "invalid_json"})
            return
        if not isinstance(payload, dict) or set(payload) - {"planning_request", "rider_decisions"}:
            self._send_json(400, {"error": "invalid_request_shape"})
            return
        if "planning_request" not in payload or "rider_decisions" not in payload:
            self._send_json(400, {"error": "missing_explicit_inputs", "required": ["planning_request", "rider_decisions"]})
            return

        planning_request = payload["planning_request"]
        rider_decisions = payload["rider_decisions"]
        try:
            preserved_submission = _load_json(SUBMISSION_FIXTURE)
            rule_set = _load_json(RULE_SET_FIXTURE)
            result = run_synthetic_scheduling_mechanics(
                planning_request,
                preserved_submission,
                rule_set,
                rider_decisions,
            )
        except SchedulingValidationError as error:
            self._send_json(422, {
                "error": "validation_error",
                "diagnostics": error.diagnostics,
            })
            return
        except SyntheticSchedulingError as error:
            self._send_json(400, {"error": "synthetic_fixture_required", "message": str(error)})
            return
        self._send_json(200, {
            "scheduling_result": result,
            "assessment_placeholders": _assessment_placeholders(rule_set),
            "fixture": {
                "synthetic": True,
                "test_only": True,
                "rule_set_id": rule_set["rule_set_id"],
                "rule_set_version": rule_set["version"],
            },
        })

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        # Keep the local API quiet; HTTP responses are visible to the caller.
        return


def create_server(port: int = DEFAULT_PORT) -> ThreadingHTTPServer:
    """Create a local HTTP server bound strictly to 127.0.0.1."""
    server = ThreadingHTTPServer((HOST, int(port)), SchedulingRequestHandler)
    server.daemon_threads = True
    return server


def main() -> None:
    port = int(os.environ.get("TRAINAIR_LOCAL_API_PORT", str(DEFAULT_PORT)))
    server = create_server(port=port)
    print(f"TrainAIR local scheduling API listening on http://{HOST}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
