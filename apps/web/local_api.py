"""Local-only JSON API for the single-rider TrainAIR prototype.

The server binds strictly to 127.0.0.1. It saves the actual confirmed onboarding
form submission, computes scheduling through the existing synthetic test-only
scheduling boundary using that saved submission (never the checked-in fixture at
runtime), and persists saved plans, rider decisions and retained plan versions (current
version mutable for decisions until superseded; earlier versions immutable/read-only)
through the SQLite adapter outside the pure engine.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import unquote, urlsplit

from trainair_engine.ports import PlanNotFound, SaveConflict, SubmissionNotFound
from trainair_plans import (
    PlanValidationError,
    SavedPlanService,
    format_api_error,
    parse_version_number,
)
from trainair_scheduling import SchedulingValidationError
from trainair_storage import (
    SQLiteSingleRiderStore,
    applied_migrations,
    migrate_database,
    resolve_db_path,
)

HOST = "127.0.0.1"
DEFAULT_PORT = 8787
MAX_BODY_BYTES = 256 * 1024
MAX_CONCURRENT_REQUESTS = int(os.environ.get("TRAINAIR_LOCAL_API_CONCURRENCY", "8"))
LOCAL_HOSTNAMES = frozenset({"127.0.0.1", "localhost"})

PLAN_PATH_RE = re.compile(r"^/api/plans/([^/]+)$")
PLAN_VERSION_PATH_RE = re.compile(r"^/api/plans/([^/]+)/versions/([^/]+)$")
PLAN_DECISIONS_PATH_RE = re.compile(r"^/api/plans/([^/]+)/decisions$")
SESSION_FEEDBACK_PATH_RE = re.compile(r"^/api/plans/([^/]+)/session-feedback$")
PLAN_GENERATE_PATH_RE = re.compile(r"^/api/plans/([^/]+)/generate$")
KAROO_EXPORT_PREVIEW_PATH_RE = re.compile(
    r"^/api/plans/([^/]+)/versions/([^/]+)/workouts/([^/]+)/karoo-export-preview$"
)
KAROO_EXPORT_PATH_RE = re.compile(
    r"^/api/plans/([^/]+)/versions/([^/]+)/workouts/([^/]+)/karoo-export$"
)
KAROO_EXPORT_RETRY_PATH_RE = re.compile(
    r"^/api/plans/([^/]+)/versions/([^/]+)/workouts/([^/]+)/karoo-export-retry$"
)


def _reject_non_finite_json(value: str) -> Any:
    raise ValueError(f"non-finite JSON constant is not allowed: {value}")


class LocalRequestError(Exception):
    def __init__(self, status: int, code: str, message: str | None = None):
        super().__init__(message or code)
        self.status = status
        self.code = code
        self.message = message


class LocalSchedulingServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address: tuple[str, int],
        handler: type[BaseHTTPRequestHandler],
        *,
        db_path: str | None = None,
        clock: Any | None = None,
        max_concurrent: int | None = None,
        karoo_adapter: Any | None = None,
    ) -> None:
        super().__init__(address, handler)
        self.db_path = resolve_db_path(db_path)
        self.store = SQLiteSingleRiderStore(self.db_path, clock=clock)
        self.service = SavedPlanService(self.store, clock=clock, karoo_adapter=karoo_adapter)
        limit = max_concurrent
        if limit is None:
            limit = int(os.environ.get("TRAINAIR_LOCAL_API_CONCURRENCY", str(MAX_CONCURRENT_REQUESTS)))
        if not isinstance(limit, int) or limit < 1:
            raise ValueError("max_concurrent must be a positive integer")
        self.request_slots = threading.BoundedSemaphore(limit)

    def server_close(self) -> None:
        try:
            super().server_close()
        finally:
            self.store.close()


class SchedulingRequestHandler(BaseHTTPRequestHandler):
    server_version = "TrainAIRLocal/0.2"
    protocol_version = "HTTP/1.1"

    @property
    def local_server(self) -> LocalSchedulingServer:
        return self.server  # type: ignore[return-value]

    def _send_json(self, status: int, payload: dict[str, Any], *, close: bool = False) -> None:
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if close:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_payload(
        self,
        status: int,
        code: str,
        message: str | None = None,
        diagnostics: list[dict[str, Any]] | None = None,
        *,
        close: bool = False,
    ) -> None:
        payload: dict[str, Any] = {"error": code}
        if message:
            payload["message"] = message
        if diagnostics:
            payload["diagnostics"] = diagnostics
        self._send_json(status, payload, close=close)

    def _host_allowed(self, raw_host: str | None) -> bool:
        if not raw_host:
            return False
        value = raw_host.strip()
        if value.startswith("["):
            return False
        hostname = value.split(":", 1)[0].lower()
        if hostname not in LOCAL_HOSTNAMES:
            return False
        if ":" in value:
            port = value.split(":", 1)[1]
            if not port.isdigit():
                return False
        return True

    def _origin_allowed(self, raw_origin: str | None) -> bool:
        if raw_origin is None or raw_origin == "":
            return True
        parsed = urlsplit(raw_origin)
        if parsed.scheme not in {"http", "https"}:
            return False
        if parsed.hostname is None or parsed.hostname.lower() not in LOCAL_HOSTNAMES:
            return False
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            return False
        return True

    def _check_local_request(self) -> None:
        if not self._host_allowed(self.headers.get("Host")):
            raise LocalRequestError(403, "host_not_allowed", "The local API only accepts local Host headers.")
        if not self._origin_allowed(self.headers.get("Origin")):
            raise LocalRequestError(403, "origin_not_allowed", "The local API only accepts local Origin headers.")

    def _read_json_body(self) -> dict[str, Any]:
        content_type = self.headers.get("Content-Type", "")
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            raise LocalRequestError(415, "unsupported_media_type", "Write endpoints require Content-Type: application/json.")
        if self.headers.get("Transfer-Encoding"):
            raise LocalRequestError(400, "chunked_not_supported", "Chunked request bodies are not supported.")
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise LocalRequestError(411, "length_required", "Content-Length is required.")
        try:
            length = int(raw_length)
        except ValueError:
            raise LocalRequestError(400, "invalid_content_length", "Content-Length must be an integer.")
        if length < 0:
            raise LocalRequestError(400, "invalid_content_length", "Content-Length must not be negative.")
        if length > MAX_BODY_BYTES:
            raise LocalRequestError(413, "request_too_large", "Request body exceeds the configured limit.")
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise LocalRequestError(400, "invalid_body_length", "Request body was shorter than Content-Length.")
        try:
            payload = json.loads(raw.decode("utf-8"), parse_constant=_reject_non_finite_json)
        except (UnicodeDecodeError, ValueError):
            raise LocalRequestError(
                400,
                "invalid_json",
                "Request body must be valid UTF-8 JSON without NaN or Infinity.",
            )
        if not isinstance(payload, dict):
            raise LocalRequestError(400, "invalid_request_shape", "Request body must be a JSON object.")
        return payload

    def _path(self) -> str:
        path = urlsplit(self.path).path
        if path != "/" and path.endswith("/"):
            path = path.rstrip("/")
        return path

    def _dispatch_get(self) -> None:
        path = self._path()
        if path == "/api/health":
            self._send_json(200, {
                "ok": True,
                "service": "trainair-local-scheduling",
                "synthetic_fixture": True,
                "storage": "sqlite",
                "schema_versions": self.local_server.store.schema_versions(),
            })
            return
        if path == "/api/karoo/auth-status":
            self._send_json(200, self.local_server.service.karoo_auth_status())
            return
        if path == "/api/karoo/authorization-url":
            self._send_json(200, self.local_server.service.karoo_authorization_url())
            return
        if path == "/api/plans":
            self._send_json(200, self.local_server.service.list_saved_plans())
            return
        match = KAROO_EXPORT_PREVIEW_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            version_number = parse_version_number(unquote(match.group(2)))
            if version_number is None:
                raise LocalRequestError(400, "invalid_version_number", "Version number must be a positive integer.")
            workout_id = unquote(match.group(3))
            self._send_json(
                200,
                self.local_server.service.preview_karoo_export(plan_id, version_number, workout_id),
            )
            return
        match = PLAN_VERSION_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            version_number = parse_version_number(unquote(match.group(2)))
            if version_number is None:
                raise LocalRequestError(400, "invalid_version_number", "Version number must be a positive integer.")
            self._send_json(200, self.local_server.service.get_plan_version(plan_id, version_number))
            return
        match = PLAN_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            self._send_json(200, self.local_server.service.get_saved_plan(plan_id))
            return
        self._send_error_payload(404, "not_found", "The requested endpoint was not found.")

    def _dispatch_post(self) -> None:
        path = self._path()
        if path == "/api/onboarding":
            payload = self._read_json_body()
            self._send_json(200, self.local_server.service.save_onboarding_submission(payload))
            return
        if path == "/api/schedule":
            payload = self._read_json_body()
            self._send_json(200, self.local_server.service.schedule(payload))
            return
        match = PLAN_DECISIONS_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            payload = self._read_json_body()
            self._send_json(200, self.local_server.service.save_rider_decisions(plan_id, payload))
            return
        match = PLAN_GENERATE_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            payload = self._read_json_body()
            self._send_json(200, self.local_server.service.generate_draft(plan_id, payload))
            return
        match = SESSION_FEEDBACK_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            payload = self._read_json_body()
            self._send_json(200, self.local_server.service.save_session_feedback(plan_id, payload))
            return
        match = KAROO_EXPORT_RETRY_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            version_number = parse_version_number(unquote(match.group(2)))
            if version_number is None:
                raise LocalRequestError(400, "invalid_version_number", "Version number must be a positive integer.")
            workout_id = unquote(match.group(3))
            payload = self._read_json_body()
            self._send_json(
                200,
                self.local_server.service.retry_karoo_workout_export(
                    plan_id, version_number, workout_id, payload
                ),
            )
            return
        match = KAROO_EXPORT_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            version_number = parse_version_number(unquote(match.group(2)))
            if version_number is None:
                raise LocalRequestError(400, "invalid_version_number", "Version number must be a positive integer.")
            workout_id = unquote(match.group(3))
            payload = self._read_json_body()
            self._send_json(
                200,
                self.local_server.service.export_karoo_workout(
                    plan_id, version_number, workout_id, payload
                ),
            )
            return
        self._send_error_payload(404, "not_found", "The requested endpoint was not found.", close=True)

    def _dispatch_put(self) -> None:
        path = self._path()
        match = PLAN_DECISIONS_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            payload = self._read_json_body()
            self._send_json(200, self.local_server.service.save_rider_decisions(plan_id, payload))
            return
        match = SESSION_FEEDBACK_PATH_RE.match(path)
        if match:
            plan_id = unquote(match.group(1))
            payload = self._read_json_body()
            self._send_json(200, self.local_server.service.save_session_feedback(plan_id, payload))
            return
        self._send_error_payload(404, "not_found", "The requested endpoint was not found.", close=True)

    def _handle(self, callback: Any) -> None:
        slots = self.local_server.request_slots
        if not slots.acquire(blocking=False):
            self.close_connection = True
            self._send_error_payload(503, "server_busy", "Too many concurrent requests; retry shortly.", close=True)
            return
        try:
            try:
                self._check_local_request()
                callback()
            except LocalRequestError as error:
                # Body/read/access errors happen before the body is consumed. Close the
                # connection so unread bytes cannot desynchronize HTTP/1.1 keep-alive.
                self.close_connection = True
                self._send_error_payload(error.status, error.code, error.message, close=True)
            except (PlanValidationError, SchedulingValidationError, SubmissionNotFound, PlanNotFound, SaveConflict) as error:
                status, payload = format_api_error(error)
                self._send_json(status, payload)
            except Exception as error:  # noqa: BLE001 - fail closed with generic error
                # Never log request bodies or rider-only notes.
                print(f"TrainAIR local API internal error: {type(error).__name__}", file=sys.stderr, flush=True)
                self._send_error_payload(500, "internal_error", "The local API could not complete the request.")
        finally:
            slots.release()

    def do_GET(self) -> None:  # noqa: N802
        self._handle(self._dispatch_get)

    def do_POST(self) -> None:  # noqa: N802
        self._handle(self._dispatch_post)

    def do_PUT(self) -> None:  # noqa: N802
        self._handle(self._dispatch_put)

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        # Keep the local API quiet and never log request bodies or notes.
        return

    def log_error(self, fmt: str, *args: Any) -> None:  # noqa: A003
        return


def create_server(
    port: int = DEFAULT_PORT,
    *,
    db_path: str | os.PathLike[str] | None = None,
    clock: Any | None = None,
    max_concurrent: int | None = None,
    karoo_adapter: Any | None = None,
) -> LocalSchedulingServer:
    """Create a local HTTP server bound strictly to 127.0.0.1."""
    return LocalSchedulingServer(
        (HOST, int(port)),
        SchedulingRequestHandler,
        db_path=None if db_path is None else str(db_path),
        clock=clock,
        max_concurrent=max_concurrent,
        karoo_adapter=karoo_adapter,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TrainAIR local single-rider JSON API")
    parser.add_argument("--db", default=None, help="SQLite database path (defaults to TRAINAIR_DB_PATH or var/trainair.sqlite3)")
    parser.add_argument("--migrate", action="store_true", help="Apply pending numbered SQL migrations and exit")
    parser.add_argument("--migrate-status", action="store_true", help="Print applied migration versions and exit")
    args = parser.parse_args(argv)
    if args.migrate:
        applied = migrate_database(args.db)
        print(f"Applied migrations: {applied if applied else 'none (already up to date)'}", flush=True)
        return 0
    if args.migrate_status:
        print(json.dumps({"schema_versions": applied_migrations(args.db)}, sort_keys=True), flush=True)
        return 0
    port = int(os.environ.get("TRAINAIR_LOCAL_API_PORT", str(DEFAULT_PORT)))
    server = create_server(port=port, db_path=args.db)
    print(f"TrainAIR local scheduling API listening on http://{HOST}:{port}", flush=True)
    print(f"SQLite storage: {server.db_path}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
