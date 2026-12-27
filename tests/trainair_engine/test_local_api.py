"""Tests for the local TrainAIR scheduling JSON API using real fixtures/boundary."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import threading
import urllib.error
import urllib.request

import pytest

ROOT = Path(__file__).resolve().parents[2]
API_PATH = ROOT / "apps" / "web" / "local_api.py"
PLAN_EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "planning-request.synthetic-example.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_api():
    spec = importlib.util.spec_from_file_location("trainair_local_api", API_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def local_server():
    api = load_api()
    server = api.create_server(port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        yield api, f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def post_json(url: str, payload: dict):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def test_local_api_health_and_happy_path_schedule(local_server):
    _api, base = local_server
    with urllib.request.urlopen(f"{base}/api/health", timeout=10) as response:
        assert response.status == 200
        health = json.loads(response.read().decode("utf-8"))
    assert health["ok"] is True

    status, payload = post_json(
        f"{base}/api/schedule",
        {
            "planning_request": load(PLAN_EXAMPLE),
            "rider_decisions": {"confirmations": []},
        },
    )
    assert status == 200
    result = payload["scheduling_result"]
    assert result["status"] == "confirmation_required"
    assert result["synthetic"] is True and result["test_only"] is True
    assert result["placement_alternatives"]
    assert result["planned_slots"] == []
    placeholders = payload["assessment_placeholders"]
    assert placeholders == [
        {"timing": "start", "week": 1},
        {"timing": "week_8", "week": 8},
    ]
    assert all(set(item) == {"timing", "week"} for item in placeholders)


def test_local_api_validation_cap_and_blocked_long_ride(local_server):
    _api, base = local_server
    bad = load(PLAN_EXAMPLE)
    bad["contract_version"] = "0.3.0"
    bad["time_zone"] = {"iana_id": "Europe/Amsterdam", "rider_confirmed": True}
    status, payload = post_json(
        f"{base}/api/schedule",
        {"planning_request": bad, "rider_decisions": {"confirmations": []}},
    )
    assert status == 422
    assert payload["error"] == "validation_error"
    assert any(item["code"] == "PLANNING_REQUEST_SCHEMA_INVALID" for item in payload["diagnostics"])

    cap = load(PLAN_EXAMPLE)
    cap["hard_constraints"]["max_sessions_per_week"] = 4
    status, payload = post_json(
        f"{base}/api/schedule",
        {"planning_request": cap, "rider_decisions": {"confirmations": []}},
    )
    assert status == 200
    cap_result = payload["scheduling_result"]
    assert cap_result["status"] == "blocked"
    assert cap_result["placement_alternatives"] == [] and cap_result["planned_slots"] == []
    assert any(
        item["reason_code"] == "SESSION_CAP_EXCEEDED" and "assessment placeholder" in item["message"]
        for item in cap_result["conflicts"]
    )

    blocked = load(PLAN_EXAMPLE)
    blocked["hard_constraints"]["blocked_dates"] = [
        {"start_date": "2027-01-09", "end_date": "2027-01-09"}
    ]
    status, payload = post_json(
        f"{base}/api/schedule",
        {"planning_request": blocked, "rider_decisions": {"confirmations": []}},
    )
    assert status == 200
    blocked_result = payload["scheduling_result"]
    assert blocked_result["status"] == "blocked"
    assert any(item["reason_code"] == "LONG_RIDE_DAY_BLOCKED" for item in blocked_result["conflicts"])


def test_local_api_carries_daily_availability_and_structured_experience(local_server):
    _api, base = local_server
    counts = {}
    result_ids = set()
    for experience in (
        "New to structured training",
        "Some structured rides",
        "Experienced with structured training",
    ):
        plan = load(PLAN_EXAMPLE)
        plan["structured_experience"] = experience
        plan["hard_constraints"]["max_sessions_per_week"] = 6
        plan["soft_preferences"]["weekday_targets"].update({
            "mon": 90, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 60,
        })
        status, payload = post_json(
            f"{base}/api/schedule",
            {"planning_request": plan, "rider_decisions": {"confirmations": []}},
        )
        assert status == 200
        result = payload["scheduling_result"]
        assert result["status"] == "confirmation_required"
        alternatives = result["placement_alternatives"]
        assert alternatives
        assert all(
            alternative["weekday"] in {"mon", "sat", "sun"}
            for alternative in alternatives
        )
        counts[experience] = len({item["session_key"] for item in alternatives})
        result_ids.add(result["result_id"])
    assert counts == {
        "New to structured training": 3,
        "Some structured rides": 4,
        "Experienced with structured training": 5,
    }
    assert len(result_ids) == 3

    invalid = load(PLAN_EXAMPLE)
    invalid["soft_preferences"]["weekday_targets"]["mon"] = -30
    status, payload = post_json(
        f"{base}/api/schedule",
        {"planning_request": invalid, "rider_decisions": {"confirmations": []}},
    )
    assert status == 422
    assert payload["error"] == "validation_error"


def test_local_api_rejects_malformed_body(local_server):
    _api, base = local_server
    request = urllib.request.Request(
        f"{base}/api/schedule",
        data=b"not-json",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(request, timeout=10)
    assert error.value.code == 400
    payload = json.loads(error.value.read().decode("utf-8"))
    assert payload["error"] == "invalid_json"


def test_local_api_accepts_explicit_rider_selection(local_server):
    _api, base = local_server
    plan = load(PLAN_EXAMPLE)
    status, payload = post_json(
        f"{base}/api/schedule",
        {"planning_request": plan, "rider_decisions": {"confirmations": []}},
    )
    assert status == 200
    result = payload["scheduling_result"]
    selection = next(item for item in result["conflicts"] if item["requires_alternative_selection"])
    alternative = next(
        item for item in result["placement_alternatives"]
        if item["session_key"] == selection["planned_session_key"]
    )
    decisions = {
        "confirmations": [{
            "conflict_id": selection["conflict_id"],
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": "2026-12-27T11:00:00Z",
            "selected_alternative_id": alternative["alternative_id"],
        }]
    }
    status, payload = post_json(
        f"{base}/api/schedule",
        {"planning_request": plan, "rider_decisions": decisions},
    )
    assert status == 200
    updated = payload["scheduling_result"]
    confirmation = next(
        item for item in updated["confirmations"]
        if item["conflict_id"] == selection["conflict_id"]
    )
    assert confirmation["status"] == "confirmed"
    assert confirmation["selected_alternative_id"] == alternative["alternative_id"]
    assert updated["status"] == "confirmation_required"
    assert updated["planned_slots"] == []
