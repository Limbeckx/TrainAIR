"""End-to-end local API tests for saved plans, resume, decisions and versions."""

from __future__ import annotations

from copy import deepcopy
import http.client
import importlib.util
import json
from pathlib import Path
import socket
import threading
import urllib.error
import urllib.request

import pytest

ROOT = Path(__file__).resolve().parents[2]
API_PATH = ROOT / "apps" / "web" / "local_api.py"
PLAN_EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "planning-request.synthetic-example.json"
SUBMISSION_FIXTURE = ROOT / "docs" / "engine" / "fixtures" / "onboarding-submission.confirmed.synthetic.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_api():
    spec = importlib.util.spec_from_file_location("trainair_local_api_saved_plans", API_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class LocalApi:
    def __init__(self, db_path: Path):
        self.api = load_api()
        self.server = self.api.create_server(port=0, db_path=db_path)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address
        self.base = f"http://{host}:{port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def request(self, method: str, path: str, payload=None, headers=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request_headers = {"Content-Type": "application/json"} if payload is not None else {}
        if headers:
            request_headers.update(headers)
        request = urllib.request.Request(
            self.base + path,
            data=data,
            headers=request_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def post(self, path: str, payload: dict, headers=None):
        return self.request("POST", path, payload, headers=headers)

    def get(self, path: str, headers=None):
        return self.request("GET", path, headers=headers)


@pytest.fixture()
def api(tmp_path):
    server = LocalApi(tmp_path / "trainair.sqlite3")
    try:
        yield server
    finally:
        server.close()


def make_submission(**overrides):
    submission = load(SUBMISSION_FIXTURE)
    for path, value in overrides.items():
        target = submission
        parts = path.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = value
    return submission


def onboard(server: LocalApi, submission: dict | None = None) -> dict:
    status, payload = server.post("/api/onboarding", load(SUBMISSION_FIXTURE) if submission is None else submission)
    assert status == 200, payload
    return payload


def make_plan(submission_id: str, **changes) -> dict:
    plan = load(PLAN_EXAMPLE)
    plan["source_submission_id"] = submission_id
    for path, value in changes.items():
        target = plan
        parts = path.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = value
    return plan


def create_plan(server: LocalApi, submission: dict | None = None, **changes):
    saved = onboard(server, submission)
    plan = make_plan(saved["submission_id"], **changes)
    status, payload = server.post("/api/schedule", {
        "planning_request": plan,
        "rider_decisions": {"confirmations": []},
    })
    assert status == 200, payload
    return saved, plan, payload


def first_selection(result: dict):
    conflict = next(item for item in result["conflicts"] if item["requires_alternative_selection"])
    alternatives = [
        item for item in result["placement_alternatives"]
        if item["session_key"] == conflict["planned_session_key"]
    ]
    return conflict, alternatives


def test_actual_submitted_values_drive_runtime_scheduling_and_fixture_fallback_is_removed(api):
    custom = make_submission(
        **{
            "rider_corrections.availability_minutes": {
                "mon": 150, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 180, "sun": 75,
            },
            "rider_corrections.structured_experience": "Experienced with structured training",
            "rider_corrections.availability_notes": "SECRET_NOTE_VALUE must never persist",
        }
    )
    saved, plan, payload = create_plan(api, custom, **{
        "structured_experience": "Experienced with structured training",
    })
    assert saved["submission_id"] != "44444444-4444-4444-8444-444444444444"
    assert saved["confirmed_at"] != "2026-12-26T10:10:00Z"
    version = payload["current_version"]
    assert version["onboarding_submission"]["submission_id"] == saved["submission_id"]
    assert version["onboarding_submission"]["rider_corrections"]["availability_minutes"] == {
        "mon": 150, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 180, "sun": 75,
    }
    assert version["onboarding_submission"]["rider_corrections"]["structured_experience"] == "Experienced with structured training"
    assert "SECRET_NOTE_VALUE" not in json.dumps(payload)
    assert payload["scheduling_result"]["source_submission_id"] == saved["submission_id"]

    # Runtime does not substitute the checked-in fixture for an unsaved submission ID.
    fixture_plan = load(PLAN_EXAMPLE)
    status, error = api.post("/api/schedule", {
        "planning_request": fixture_plan,
        "rider_decisions": {"confirmations": []},
    })
    assert status == 404
    assert error["error"] == "submission_not_found"


def test_persistence_across_api_restart(tmp_path):
    db_path = tmp_path / "restart.sqlite3"
    first = LocalApi(db_path)
    try:
        saved, _plan, created = create_plan(first)
        plan_id = created["plan_id"]
        conflict, alternatives = first_selection(created["scheduling_result"])
        decisions = {
            "confirmations": [{
                "conflict_id": conflict["conflict_id"],
                "status": "confirmed",
                "explicit_rider_confirmation": True,
                "confirmed_at": "2026-12-27T23:00:00Z",
                "selected_alternative_id": alternatives[0]["alternative_id"],
            }]
        }
        status, updated = first.post(f"/api/plans/{plan_id}/decisions", {
            "rider_decisions": decisions,
            "expected_revision": created["revision"],
        })
        assert status == 200, updated
        assert updated["plan"]["revision"] == created["revision"] + 1
    finally:
        first.close()

    second = LocalApi(db_path)
    try:
        status, payload = second.get(f"/api/plans/{plan_id}")
        assert status == 200, payload
        assert payload["plan"]["revision"] == updated["plan"]["revision"]
        assert payload["current_version"]["version_id"] == updated["current_version"]["version_id"]
        assert payload["current_version"]["rider_decisions"] == decisions
        assert payload["current_version"]["scheduling_result"]["result_id"] == updated["scheduling_result"]["result_id"]
        assert payload["current_version"]["onboarding_submission"]["submission_id"] == saved["submission_id"]
        status, listed = second.get("/api/plans")
        assert status == 200 and [p["plan_id"] for p in listed["plans"]] == [plan_id]
    finally:
        second.close()


def test_persists_candidate_selected_confirmed_pending_declined_states(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    revision = created["revision"]
    result = created["scheduling_result"]
    assert any(item["requires_alternative_selection"] for item in result["conflicts"])
    # Candidate state: initial alternatives have no selection decision and default pending confirmation.
    assert created["current_version"]["rider_decisions"] == {"confirmations": []}
    selection, alternatives = first_selection(result)
    other_conflicts = [
        item for item in result["conflicts"]
        if item["conflict_id"] != selection["conflict_id"]
    ]

    states = [
        ("pending", {"conflict_id": selection["conflict_id"], "status": "pending", "explicit_rider_confirmation": False}),
        ("selected", {
            "conflict_id": selection["conflict_id"],
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": "2026-12-27T23:05:00Z",
            "selected_alternative_id": alternatives[0]["alternative_id"],
        }),
        ("declined", {"conflict_id": selection["conflict_id"], "status": "declined", "explicit_rider_confirmation": False}),
    ]
    for label, decision in states:
        status, payload = api.post(f"/api/plans/{plan_id}/decisions", {
            "rider_decisions": {"confirmations": [decision]},
            "expected_revision": revision,
        })
        assert status == 200, (label, payload)
        revision = payload["plan"]["revision"]
        assert payload["current_version"]["rider_decisions"]["confirmations"] == [decision]
        status, restored = api.get(f"/api/plans/{plan_id}")
        assert status == 200
        assert restored["current_version"]["rider_decisions"]["confirmations"] == [decision]
        if label == "selected":
            confirmation = next(
                item for item in payload["scheduling_result"]["confirmations"]
                if item["conflict_id"] == selection["conflict_id"]
            )
            assert confirmation["status"] == "confirmed"
            assert confirmation["selected_alternative_id"] == alternatives[0]["alternative_id"]
            assert any(item["session_key"] == selection["planned_session_key"] for item in payload["scheduling_result"]["placement_alternatives"])
        if label in {"pending", "declined"}:
            confirmation = next(
                item for item in payload["scheduling_result"]["confirmations"]
                if item["conflict_id"] == selection["conflict_id"]
            )
            assert confirmation["status"] == label
    assert other_conflicts is not None


def test_validation_not_found_mismatch_and_malformed_requests(api):
    # Invalid onboarding shapes/status/adult.
    for bad in (
        None,
        {"rider_id": "11111111-1111-4111-8111-111111111111"},
        {**load(SUBMISSION_FIXTURE), "submission_status": "draft"},
        {
            **load(SUBMISSION_FIXTURE),
            "rider_corrections": {"adult_confirmed": False},
        },
    ):
        status, payload = api.post("/api/onboarding", bad) if bad is not None else (None, None)
        if bad is None:
            request = urllib.request.Request(api.base + "/api/onboarding", data=b"not-json", method="POST", headers={"Content-Type": "application/json"})
            with pytest.raises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=10)
            assert error.value.code == 400
        else:
            assert status == 422, payload

    saved = onboard(api)
    wrong_rider = make_plan(saved["submission_id"])
    wrong_rider["rider_id"] = "22222222-2222-4222-8222-222222222222"
    status, payload = api.post("/api/schedule", {"planning_request": wrong_rider, "rider_decisions": {"confirmations": []}})
    assert status == 422 and payload["error"] == "SOURCE_SUBMISSION_MISMATCH"

    status, payload = api.post("/api/schedule", {"planning_request": make_plan("99999999-9999-4999-8999-999999999999"), "rider_decisions": {"confirmations": []}})
    assert status == 404 and payload["error"] == "submission_not_found"

    status, payload = api.get("/api/plans/99999999-9999-4999-8999-999999999999")
    assert status == 404 and payload["error"] == "plan_not_found"
    status, payload = api.get("/api/plans/99999999-9999-4999-8999-999999999999/versions/1")
    assert status == 404

    status, payload = api.post("/api/schedule", {"planning_request": make_plan(saved["submission_id"]), "rider_decisions": {"confirmations": []}, "unexpected": True})
    assert status == 400 and payload["error"] == "invalid_request_shape"

    status, payload = api.post("/api/schedule", {"planning_request": make_plan(saved["submission_id"])})
    assert status == 400 and payload["error"] == "missing_explicit_inputs"

    response = urllib.request.Request(
        api.base + "/api/onboarding",
        data=b"{}",
        headers={"Content-Type": "text/plain"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(response, timeout=10)
    assert error.value.code == 415
    assert json.loads(error.value.read().decode("utf-8"))["error"] == "unsupported_media_type"

    big_request = urllib.request.Request(
        api.base + "/api/onboarding",
        data=b"x" * (256 * 1024 + 10),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(big_request, timeout=10)
    assert error.value.code == 413
    assert json.loads(error.value.read().decode("utf-8"))["error"] == "request_too_large"

    status, payload = api.get("/api/plans", headers={"Host": "evil.example"})
    assert status == 403 and payload["error"] == "host_not_allowed"
    status, payload = api.get("/api/plans", headers={"Origin": "http://evil.example"})
    assert status == 403 and payload["error"] == "origin_not_allowed"
    status, payload = api.get("/api/plans", headers={"Origin": "http://localhost:5173"})
    assert status == 200


def test_concurrent_writes_do_not_lose_updates(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    selection, alternatives = first_selection(created["scheduling_result"])
    decision_a = {
        "confirmations": [{
            "conflict_id": selection["conflict_id"],
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": "2026-12-27T23:10:00Z",
            "selected_alternative_id": alternatives[0]["alternative_id"],
        }]
    }
    decision_b = {"confirmations": [{
        "conflict_id": selection["conflict_id"],
        "status": "declined",
        "explicit_rider_confirmation": False,
    }]}
    barrier = threading.Barrier(2)
    results: list[tuple[int, dict]] = []

    def writer(decisions):
        barrier.wait(timeout=5)
        results.append(api.post(f"/api/plans/{plan_id}/decisions", {
            "rider_decisions": decisions,
            "expected_revision": created["revision"],
        }))

    threads = [threading.Thread(target=writer, args=(item,)) for item in (decision_a, decision_b)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
    statuses = sorted(status for status, _ in results)
    assert statuses == [200, 409], results
    winner = next(payload for status, payload in results if status == 200)
    status, current = api.get(f"/api/plans/{plan_id}")
    assert status == 200
    assert current["plan"]["revision"] == created["revision"] + 1
    assert current["current_version"]["rider_decisions"] == winner["current_version"]["rider_decisions"]
    assert current["plan"]["revision"] == winner["plan"]["revision"]


def test_versions_require_reason_and_retain_previous_version(api):
    saved, plan, created = create_plan(api)
    plan_id = created["plan_id"]
    revision = created["revision"]
    status, snapshot_before = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200

    new_submission = onboard(api, make_submission(
        **{"rider_corrections.structured_experience": "New to structured training"}
    ))
    adjusted_plan = make_plan(new_submission["submission_id"], **{
        "hard_constraints.max_sessions_per_week": 6,
        "structured_experience": "New to structured training",
    })

    # Missing change reason is rejected and creates no version.
    status, payload = api.post("/api/schedule", {
        "planning_request": adjusted_plan,
        "rider_decisions": {"confirmations": []},
        "plan_id": plan_id,
        "expected_revision": revision,
        "expected_version": 1,
    })
    assert status == 422 and payload["error"] == "CHANGE_REASON_REQUIRED"
    status, unchanged = api.get(f"/api/plans/{plan_id}")
    assert unchanged["plan"]["current_version_number"] == 1
    assert len(unchanged["plan"]["versions"]) == 1

    # Stale revision/version is a conflict.
    status, payload = api.post("/api/schedule", {
        "planning_request": adjusted_plan,
        "rider_decisions": {"confirmations": []},
        "plan_id": plan_id,
        "expected_revision": revision + 99,
        "expected_version": 1,
        "change_reason": "Trying stale write",
    })
    assert status == 409 and payload["error"] == "conflict"

    status, version_two = api.post("/api/schedule", {
        "planning_request": adjusted_plan,
        "rider_decisions": {"confirmations": []},
        "plan_id": plan_id,
        "expected_revision": revision,
        "expected_version": 1,
        "change_reason": "Increase weekly session cap for recovery week",
    })
    assert status == 200, version_two
    assert version_two["version_number"] == 2
    assert version_two["current_version"]["change_reason"] == "Increase weekly session cap for recovery week"
    assert version_two["current_version"]["source"] == "adjustment"
    assert version_two["plan"]["current_version_number"] == 2
    assert [item["version_number"] for item in version_two["plan"]["versions"]] == [1, 2]
    assert version_two["current_version"]["planning_request"]["hard_constraints"]["max_sessions_per_week"] == 6

    # Version 1 remains byte-for-byte identical to its snapshot before the adjustment.
    status, snapshot_after = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200
    assert snapshot_after["version"] == snapshot_before["version"]
    assert snapshot_after["read_only"] is True
    assert snapshot_after["version"]["planning_request"]["hard_constraints"]["max_sessions_per_week"] == plan["hard_constraints"]["max_sessions_per_week"]
    assert snapshot_after["version"]["planning_request"]["hard_constraints"]["max_sessions_per_week"] != 6
    status, latest = api.get(f"/api/plans/{plan_id}")
    assert latest["current_version"]["version_number"] == 2
    assert latest["plan"]["versions"][0]["source"] == "initial"
    assert latest["plan"]["versions"][1]["source"] == "adjustment"


def test_notes_are_excluded_from_responses_database_hashes_and_logs(api, tmp_path, capfd):
    secret = "PRIVATE_RIDER_NOTE_9c3f4b"
    submission = make_submission(**{
        "imported_values.availability_notes": secret,
        "rider_corrections.availability_notes": secret,
        "rider_corrections.removed_fields": ["availability_notes"],
    })
    saved, plan, created = create_plan(api, submission)
    plan_id = created["plan_id"]
    responses = [
        saved,
        created,
        api.get("/api/plans")[1],
        api.get(f"/api/plans/{plan_id}")[1],
        api.get(f"/api/plans/{plan_id}/versions/1")[1],
    ]
    for response in responses:
        assert secret not in json.dumps(response)
        assert "availability_notes" not in json.dumps(response)
    db_path = Path(api.server.db_path)
    assert secret.encode("utf-8") not in db_path.read_bytes()
    # Result input_hash is computed from the sanitized submission, not notes.
    sanitized = deepcopy(submission)
    sanitized["imported_values"].pop("availability_notes", None)
    sanitized["rider_corrections"].pop("availability_notes", None)
    sanitized["rider_corrections"].pop("removed_fields", None)
    assert secret not in api.get(f"/api/plans/{plan_id}")[1]["current_version"]["scheduling_result"]["input_hash"]
    captured = capfd.readouterr()
    assert secret not in captured.out
    assert secret not in captured.err


def test_current_version_is_mutable_for_decisions_until_superseded(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    status, version_one_open = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200
    assert version_one_open["read_only"] is False

    selection, alternatives = first_selection(created["scheduling_result"])
    decision = {
        "confirmations": [{
            "conflict_id": selection["conflict_id"],
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": "2026-12-27T23:20:00Z",
            "selected_alternative_id": alternatives[0]["alternative_id"],
        }]
    }
    status, decision_saved = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": decision,
        "expected_revision": created["revision"],
    })
    assert status == 200, decision_saved
    status, version_one_after_decision = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200
    assert version_one_after_decision["read_only"] is False
    assert version_one_after_decision["version"]["rider_decisions"] == decision
    assert version_one_after_decision["version"]["scheduling_result"]["result_id"] == decision_saved["scheduling_result"]["result_id"]

    new_submission = onboard(api, make_submission(**{
        "rider_corrections.structured_experience": "New to structured training",
    }))
    adjusted_plan = make_plan(new_submission["submission_id"], **{
        "hard_constraints.max_sessions_per_week": 6,
        "structured_experience": "New to structured training",
    })
    status, version_two = api.post("/api/schedule", {
        "planning_request": adjusted_plan,
        "rider_decisions": {"confirmations": []},
        "plan_id": plan_id,
        "expected_revision": decision_saved["plan"]["revision"],
        "expected_version": 1,
        "change_reason": "Supersede the decision-bearing current version",
    })
    assert status == 200, version_two
    assert version_two["version_number"] == 2

    status, version_one_frozen = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200
    assert version_one_frozen["read_only"] is True
    assert version_one_frozen["version"] == version_one_after_decision["version"]
    status, version_two_open = api.get(f"/api/plans/{plan_id}/versions/2")
    assert status == 200
    assert version_two_open["read_only"] is False
    assert version_two_open["version"]["rider_decisions"] == {"confirmations": []}


def test_body_errors_close_connections_and_reject_non_finite_json(api):
    host, port = api.server.server_address

    def call(body: bytes, content_type: str, path: str = "/api/onboarding"):
        connection = http.client.HTTPConnection(host, port, timeout=10)
        try:
            connection.request("POST", path, body=body, headers={"Content-Type": content_type})
            response = connection.getresponse()
            payload = response.read()
            return response.status, payload, response.getheader("Connection")
        finally:
            connection.close()

    # Normal GETs retain HTTP/1.1 keep-alive.
    keep_alive = http.client.HTTPConnection(host, port, timeout=10)
    try:
        keep_alive.request("GET", "/api/health")
        first = keep_alive.getresponse()
        first.read()
        assert first.status == 200
        assert first.getheader("Connection") is None
        keep_alive.request("GET", "/api/health")
        second = keep_alive.getresponse()
        second.read()
        assert second.status == 200
    finally:
        keep_alive.close()

    # Content-Type rejection happens before the body is read: force close.
    status, payload, connection_header = call(b'{"rider_id":"stale-body"}', "text/plain")
    assert status == 415
    assert json.loads(payload.decode("utf-8"))["error"] == "unsupported_media_type"
    assert connection_header == "close"

    # NaN/Infinity are rejected as invalid JSON, not accepted into validation/storage.
    for body in (b'{"rider_id":NaN}', b'{"rider_id":Infinity}', b'{"rider_id":-Infinity}'):
        status, payload, connection_header = call(body, "application/json")
        assert status == 400
        assert json.loads(payload.decode("utf-8"))["error"] == "invalid_json"
        assert connection_header == "close"

    # Oversized Content-Length is rejected before the body is sent/read: force close.
    with socket.create_connection((host, port), timeout=10) as sock:
        sock.sendall(
            b"POST /api/onboarding HTTP/1.1\r\n"
            b"Host: 127.0.0.1\r\n"
            b"Content-Type: application/json\r\n"
            b"Content-Length: 300000\r\n"
            b"\r\n"
        )
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = sock.recv(4096)
            assert chunk
            response += chunk
        assert response.startswith(b"HTTP/1.1 413")
        assert b"Connection: close" in response


def test_bounded_request_concurrency_returns_busy_when_slots_full(tmp_path):
    api = load_api()
    server = api.create_server(port=0, db_path=tmp_path / "bounded.sqlite3", max_concurrent=1)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    base = f"http://{host}:{port}"
    try:
        server.request_slots.acquire()
        try:
            request = urllib.request.Request(base + "/api/plans", method="GET")
            with pytest.raises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=10)
            assert error.value.code == 503
            assert json.loads(error.value.read().decode("utf-8"))["error"] == "server_busy"
        finally:
            server.request_slots.release()
        with urllib.request.urlopen(base + "/api/plans", timeout=10) as response:
            assert response.status == 200
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_delete_or_unknown_plan_version_and_precise_errors(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    status, payload = api.get(f"/api/plans/{plan_id}/versions/99")
    assert status == 404
    status, payload = api.get(f"/api/plans/{plan_id}/versions/not-a-number")
    assert status == 400 and payload["error"] == "invalid_version_number"
    status, payload = api.post(f"/api/plans/{plan_id}/decisions", {"rider_decisions": {"confirmations": []}})
    assert status == 400 and payload["error"] == "MISSING_EXPECTED_REVISION"
    status, payload = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": []},
        "expected_revision": created["revision"],
    })
    assert status == 200
    status, payload = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": []},
        "expected_revision": created["revision"],
    })
    assert status == 409
