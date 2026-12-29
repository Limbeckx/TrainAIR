"""Contract and end-to-end API tests for manual session status and RPE feedback."""

from __future__ import annotations

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import threading
import urllib.error
import urllib.request
from uuid import uuid4

import pytest

from trainair_contracts import make_contract_validators
from trainair_engine.ports import SaveConflict
from trainair_plans import SavedPlanService, _confirmed_placements
from trainair_scheduling import run_synthetic_scheduling_mechanics
from trainair_storage import SQLiteSingleRiderStore, migrate_database

ROOT = Path(__file__).resolve().parents[2]
API_PATH = ROOT / "apps" / "web" / "local_api.py"
PLAN_EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "planning-request.synthetic-example.json"
SUBMISSION_FIXTURE = ROOT / "docs" / "engine" / "fixtures" / "onboarding-submission.confirmed.synthetic.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_api():
    spec = importlib.util.spec_from_file_location("trainair_local_api_session_feedback", API_PATH)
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


def make_plan(submission_id: str, **changes) -> dict:
    plan = load(PLAN_EXAMPLE)
    plan["source_submission_id"] = submission_id
    # Available short weekdays are mon and sun; sat is only eligible for long rides.
    # This keeps a single deterministically placed long session while short
    # sessions still require explicit selection (so the calendar shows placements).
    plan.setdefault("soft_preferences", {})["weekday_targets"] = {
        "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 60,
    }
    plan.setdefault("hard_constraints", {})["max_sessions_per_week"] = 6
    for path, value in changes.items():
        target = plan
        parts = path.split(".")
        for part in parts[:-1]:
            target = target[part]
        target[parts[-1]] = value
    return plan


def onboard(server: LocalApi, submission: dict | None = None) -> dict:
    status, payload = server.post("/api/onboarding", load(SUBMISSION_FIXTURE) if submission is None else submission)
    assert status == 200, payload
    return payload


def create_plan(server: LocalApi, submission: dict | None = None, **changes):
    saved = onboard(server, submission)
    plan = make_plan(saved["submission_id"], **changes)
    status, payload = server.post("/api/schedule", {
        "planning_request": plan,
        "rider_decisions": {"confirmations": []},
    })
    assert status == 200, payload
    return saved, plan, payload


def placements_by_session(result: dict) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    for alternative in result["placement_alternatives"]:
        grouped.setdefault(alternative["session_key"], []).append(alternative)
    return grouped


def confirmed_identity(created: dict) -> dict:
    """Return the deterministic single-option confirmed placement identity."""
    result = created["scheduling_result"]
    grouped = placements_by_session(result)
    single = next(
        (alternatives[0] for alternatives in grouped.values() if len(alternatives) == 1),
        None,
    )
    assert single is not None
    return {"session_key": single["session_key"], "alternative_id": single["alternative_id"]}


def select_first_alternative(server: LocalApi, created: dict):
    result = created["scheduling_result"]
    selection = next(item for item in result["conflicts"] if item["requires_alternative_selection"])
    alternatives = [
        item for item in result["placement_alternatives"]
        if item["session_key"] == selection["planned_session_key"]
    ]
    decision = {
        "conflict_id": selection["conflict_id"],
        "status": "confirmed",
        "explicit_rider_confirmation": True,
        "confirmed_at": "2026-12-28T10:00:00Z",
        "selected_alternative_id": alternatives[0]["alternative_id"],
    }
    status, updated = server.post(f"/api/plans/{created['plan_id']}/decisions", {
        "rider_decisions": {"confirmations": [decision]},
        "expected_revision": created["revision"],
    })
    assert status == 200, updated
    return updated, alternatives[0], alternatives[1]


def feedback_payload(expected_revision: int, identity: dict, status: str = "completed", **extra) -> dict:
    body = {
        "expected_revision": expected_revision,
        "session_identity": identity,
        "status": status,
    }
    body.update(extra)
    return body


def test_pre_existing_base_plan_decisions_feedback_and_adjustment_carry_forward(tmp_path):
    """A populated database created before the feedback PR must keep working.

    Base-commit session/alternative IDs are derived from that version's request_id.
    After migrating to schema 3, decisions must still reference those stored IDs,
    and feedback recorded on a confirmed placement must carry forward to an
    adjustment that keeps the same placement.
    """
    db_path = tmp_path / "legacy-base.sqlite3"
    old_migrations = tmp_path / "old_migrations"
    old_migrations.mkdir()
    for name in ("001_initial.sql", "002_indexes.sql"):
        shutil.copy(ROOT / "migrations" / name, old_migrations / name)
    rule_set = load(
        ROOT / "docs" / "engine" / "rules" / "test-fixtures" / "raise-ftp-8w.complete.test-only.json"
    )
    old_store = SQLiteSingleRiderStore(db_path, migrations_dir=old_migrations)
    try:
        saved = load(SUBMISSION_FIXTURE)
        saved["submission_id"] = str(uuid4())
        saved["confirmed_at"] = "2026-12-27T21:55:00.000Z"
        old_store.save_onboarding_submission(saved)
        plan_request = make_plan(saved["submission_id"])
        plan_request["request_id"] = str(uuid4())
        plan_request["confirmed_at"] = "2026-12-27T21:55:00.000Z"
        decisions = {"confirmations": []}
        # Base-commit code derived session/alternative IDs from request_id,
        # which is the scheduler's default identity seed.
        result = run_synthetic_scheduling_mechanics(plan_request, saved, rule_set, decisions)
        now = "2026-12-27T22:00:00.000Z"
        plan_id = str(uuid4())
        version_id = str(uuid4())
        version = {
            "contract_version": "0.1.0",
            "version_id": version_id,
            "plan_id": plan_id,
            "rider_id": saved["rider_id"],
            "version_number": 1,
            "created_at": now,
            "change_reason": "Initial plan",
            "source": "initial",
            "onboarding_submission": saved,
            "planning_request": plan_request,
            "scheduling_result": result,
            "rider_decisions": decisions,
            "rule_set_reference": result["rule_set_reference"],
            "assessment_placeholders": [{"timing": "start", "week": 1}, {"timing": "week_8", "week": 8}],
        }
        plan = {
            "contract_version": "0.1.0",
            "plan_id": plan_id,
            "rider_id": saved["rider_id"],
            "created_at": now,
            "updated_at": now,
            "current_version_number": 1,
            "current_version_id": version_id,
            "status": result["status"],
            "revision": 1,
            "rule_set_reference": result["rule_set_reference"],
            "versions": [{
                "version_number": 1,
                "version_id": version_id,
                "created_at": now,
                "change_reason": "Initial plan",
                "source": "initial",
            }],
        }
        old_store.create_saved_plan(
            plan,
            version,
            submission=saved,
            planning_request=plan_request,
            result=result,
            decisions=decisions,
        )
        assert old_store.schema_versions() == [1, 2]
        old_grouped = placements_by_session(result)
        old_single_identity = next(
            {"session_key": alternatives[0]["session_key"], "alternative_id": alternatives[0]["alternative_id"]}
            for alternatives in old_grouped.values() if len(alternatives) == 1
        )
    finally:
        old_store.close()

    assert migrate_database(db_path) == [3, 4, 5, 6]
    store = SQLiteSingleRiderStore(db_path)
    try:
        assert store.schema_versions() == [1, 2, 3, 4, 5, 6]
        service = SavedPlanService(store)
        restored = service.get_saved_plan(plan_id)
        assert restored["plan"]["status"] == "confirmation_required"
        restored_result = restored["current_version"]["scheduling_result"]
        selection = next(
            item for item in restored_result["conflicts"] if item["requires_alternative_selection"]
        )
        alternatives = placements_by_session(restored_result)[selection["planned_session_key"]]
        decision = {
            "conflict_id": selection["conflict_id"],
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": "2026-12-28T09:00:00Z",
            "selected_alternative_id": alternatives[0]["alternative_id"],
        }
        decided = service.save_rider_decisions(plan_id, {
            "rider_decisions": {"confirmations": [decision]},
            "expected_revision": 1,
        })
        assert decided["revision"] == 2
        assert {alt["session_key"] for alt in decided["scheduling_result"]["placement_alternatives"]} == {
            alt["session_key"] for alt in restored_result["placement_alternatives"]
        }
        assert decided["current_version"]["scheduling_result"]["status"] == "confirmation_required"

        saved_feedback = service.save_session_feedback(plan_id, {
            "expected_revision": 2,
            "session_identity": old_single_identity,
            "status": "completed",
            "rpe": 6,
        })
        assert saved_feedback["revision"] == 3
        assert saved_feedback["session_feedback"][0]["session_identity"] == old_single_identity

        current_request = deepcopy(decided["current_version"]["planning_request"])
        current_request["hard_constraints"]["max_sessions_per_week"] = 7
        adjusted = service.schedule({
            "planning_request": current_request,
            "rider_decisions": {"confirmations": []},
            "plan_id": plan_id,
            "expected_revision": 3,
            "expected_version": 1,
            "change_reason": "Adjust pre-existing plan",
        })
        assert adjusted["plan"]["current_version_number"] == 2
        assert len(adjusted["session_feedback"]) == 1
        carried = adjusted["session_feedback"][0]
        assert carried["session_identity"] == old_single_identity
        assert carried["status"] == "completed" and carried["rpe"] == 6
        assert carried["source_version_number"] == 1
        old_version = service.get_plan_version(plan_id, 1)
        assert old_version["read_only"] is True
        assert old_version["session_feedback"][0]["feedback_id"] == (
            saved_feedback["session_feedback"][0]["feedback_id"]
        )
    finally:
        store.close()


def test_session_feedback_contract_statuses_and_rpe_boundaries():
    validators = make_contract_validators()
    valid = load(ROOT / "docs" / "contracts" / "examples" / "valid-examples.json")["session-feedback"]
    for example in valid:
        assert not list(validators["session-feedback"].iter_errors(example))
    base = valid[0]
    for status in ("scheduled", "completed", "skipped", "missed"):
        assert validators["session-feedback"].is_valid({**base, "status": status})
    assert validators["session-feedback"].is_valid({k: v for k, v in base.items() if k != "rpe"})
    for rpe in (1, 10):
        assert validators["session-feedback"].is_valid({**base, "rpe": rpe})
    for rpe in (0, 11, 1.5, "7", None, True):
        assert not validators["session-feedback"].is_valid({**base, "rpe": rpe})
    for invalid in (
        {**base, "status": "done"},
        {**base, "source": "computed"},
        {**base, "session_identity": {"session_key": "session-a"}},
        {**base, "session_identity": {
            "session_key": "session-a",
            "alternative_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "slot_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        }},
        {k: v for k, v in base.items() if k != "feedback_id"},
        {**base, "unexpected": True},
    ):
        assert not validators["session-feedback"].is_valid(invalid)


def test_save_edit_clear_persist_across_api_restart(api, tmp_path):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    identity = confirmed_identity(created)
    status, initial = api.get(f"/api/plans/{plan_id}")
    assert status == 200 and initial["session_feedback"] == []

    status, saved = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        created["revision"], identity, "completed", rpe=7,
    ))
    assert status == 200, saved
    record = saved["session_feedback"][0]
    assert record["status"] == "completed" and record["rpe"] == 7
    assert record["plan_id"] == plan_id
    assert record["version_id"] == created["current_version"]["version_id"]
    assert record["version_number"] == 1
    assert record["rider_id"] == created["plan"]["rider_id"]
    assert record["session_identity"] == identity
    assert record["source"] == "manual"
    assert record["source_version_id"] == created["current_version"]["version_id"]
    assert record["source_version_number"] == 1
    assert record["created_at"] == record["updated_at"]
    first_feedback_id = record["feedback_id"]
    first_created_at = record["created_at"]
    revision = saved["plan"]["revision"]
    assert revision == created["revision"] + 1

    # Editing keeps the feedback identity and created timestamp while changing values.
    status, edited = api.request("PUT", f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        revision, identity, "completed", rpe=8,
    ))
    assert status == 200, edited
    edited_record = edited["session_feedback"][0]
    assert edited_record["feedback_id"] == first_feedback_id
    assert edited_record["created_at"] == first_created_at
    assert edited_record["rpe"] == 8
    assert edited_record["updated_at"] >= first_created_at
    revision = edited["plan"]["revision"]

    # Explicit clear operation removes rpe instead of storing null; status can change.
    status, cleared = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        revision, identity, "skipped", clear_rpe=True,
    ))
    assert status == 200, cleared
    cleared_record = cleared["session_feedback"][0]
    assert cleared_record["status"] == "skipped"
    assert "rpe" not in cleared_record
    assert cleared_record["feedback_id"] == first_feedback_id
    revision = cleared["plan"]["revision"]

    status, current = api.get(f"/api/plans/{plan_id}")
    assert status == 200 and current["session_feedback"] == [cleared_record]
    status, current_version = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200 and current_version["read_only"] is False
    assert current_version["session_feedback"] == [cleared_record]

    # Persist across an API process restart against the same database.
    restarted = LocalApi(tmp_path / "trainair.sqlite3")
    try:
        status, restored = restarted.get(f"/api/plans/{plan_id}")
        assert status == 200
        assert restored["plan"]["revision"] == revision
        assert restored["session_feedback"] == [cleared_record]
    finally:
        restarted.close()


def test_session_feedback_slot_id_confirmed_planned_slot_api(tmp_path):
    ready = load(ROOT / "docs" / "contracts" / "examples" / "scheduling-result.ready-for-engine.synthetic-example.json")
    assert _confirmed_placements(ready) == [{
        "session_key": "synthetic-session-1",
        "slot_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
    }]
    not_ready = deepcopy(ready)
    not_ready["status"] = "confirmation_required"
    assert _confirmed_placements(not_ready) == []

    db_path = tmp_path / "slot-plan.sqlite3"
    store = SQLiteSingleRiderStore(db_path)
    try:
        saved = load(SUBMISSION_FIXTURE)
        plan_request = load(PLAN_EXAMPLE)
        decisions = {"confirmations": []}
        now = "2026-12-27T22:00:00.000Z"
        plan_id = str(uuid4())
        version_id = str(uuid4())
        version = {
            "contract_version": "0.1.0",
            "version_id": version_id,
            "plan_id": plan_id,
            "rider_id": saved["rider_id"],
            "version_number": 1,
            "created_at": now,
            "change_reason": "Initial plan",
            "source": "initial",
            "onboarding_submission": saved,
            "planning_request": plan_request,
            "scheduling_result": ready,
            "rider_decisions": decisions,
            "rule_set_reference": ready["rule_set_reference"],
            "assessment_placeholders": [],
        }
        plan = {
            "contract_version": "0.1.0",
            "plan_id": plan_id,
            "rider_id": saved["rider_id"],
            "created_at": now,
            "updated_at": now,
            "current_version_number": 1,
            "current_version_id": version_id,
            "status": "ready_for_engine",
            "revision": 1,
            "rule_set_reference": ready["rule_set_reference"],
            "versions": [{
                "version_number": 1,
                "version_id": version_id,
                "created_at": now,
                "change_reason": "Initial plan",
                "source": "initial",
            }],
        }
        store.create_saved_plan(
            plan,
            version,
            submission=saved,
            planning_request=plan_request,
            result=ready,
            decisions=decisions,
        )
    finally:
        store.close()

    server = LocalApi(db_path)
    try:
        identity = {
            "session_key": "synthetic-session-1",
            "slot_id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        }
        status, payload = server.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
            1, identity, "completed", rpe=7,
        ))
        assert status == 200, payload
        record = payload["session_feedback"][0]
        assert record["session_identity"] == identity
        assert record["status"] == "completed" and record["rpe"] == 7
        status, payload = server.request("PUT", f"/api/plans/{plan_id}/session-feedback", feedback_payload(
            2, identity, "skipped", clear_rpe=True,
        ))
        assert status == 200, payload
        assert payload["session_feedback"][0]["status"] == "skipped"
        assert "rpe" not in payload["session_feedback"][0]
    finally:
        server.close()


def test_feedback_outside_target_confirmation_path(api):
    _saved, _plan, created = create_plan(api, **{
        "soft_preferences.weekday_targets": {
            "mon": 30, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 60,
        },
    })
    plan_id = created["plan_id"]
    result = created["scheduling_result"]
    selection = next(
        item for item in result["conflicts"]
        if item.get("requires_alternative_selection") and item.get("planned_session_key")
    )
    alternatives = [
        item for item in result["placement_alternatives"]
        if item["session_key"] == selection["planned_session_key"]
    ]
    chosen = next(item for item in alternatives if item["weekday"] == "mon")
    identity = {"session_key": chosen["session_key"], "alternative_id": chosen["alternative_id"]}
    selection_decision = {
        "conflict_id": selection["conflict_id"],
        "status": "confirmed",
        "explicit_rider_confirmation": True,
        "confirmed_at": "2026-12-28T10:10:00Z",
        "selected_alternative_id": chosen["alternative_id"],
    }
    status, selected = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": [selection_decision]},
        "expected_revision": created["revision"],
    })
    assert status == 200, selected
    outside = next(
        item for item in selected["scheduling_result"]["conflicts"]
        if item.get("alternative_id") == chosen["alternative_id"]
        and item.get("requires_explicit_rider_confirmation")
    )
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        selected["plan"]["revision"], identity, "completed",
    ))
    assert status == 422 and payload["error"] == "PLACEMENT_NOT_CONFIRMED"

    outside_decision = {
        "conflict_id": outside["conflict_id"],
        "status": "confirmed",
        "explicit_rider_confirmation": True,
        "confirmed_at": "2026-12-28T10:11:00Z",
    }
    status, confirmed = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": [selection_decision, outside_decision]},
        "expected_revision": selected["plan"]["revision"],
    })
    assert status == 200, confirmed
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        confirmed["plan"]["revision"], identity, "completed", rpe=7,
    ))
    assert status == 200, payload
    assert payload["session_feedback"][0]["rpe"] == 7


def test_feedback_validation_statuses_rpe_and_revision(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    identity = confirmed_identity(created)
    rev = created["revision"]

    for invalid_status in ("done", 1, None, ""):
        status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", {
            "expected_revision": rev, "session_identity": identity, "status": invalid_status,
        })
        assert status == 422 and payload["error"] == "INVALID_SESSION_STATUS"

    for invalid_rpe in (0, 11, 1.5, "7", None, True):
        status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
            rev, identity, "completed", rpe=invalid_rpe,
        ))
        assert status == 422 and payload["error"] == "INVALID_RPE", (invalid_rpe, payload)

    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        rev, identity, "completed", rpe=7, clear_rpe=True,
    ))
    assert status == 422 and payload["error"] == "RPE_CLEAR_CONFLICT"
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        rev, identity, "completed", clear_rpe="yes",
    ))
    assert status == 422 and payload["error"] == "INVALID_CLEAR_RPE"
    for missing in ("session_identity", "status", "expected_revision"):
        body = feedback_payload(rev, identity, "completed", rpe=7)
        body.pop(missing)
        status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", body)
        assert status == 400 and payload["error"] == f"missing_{missing}"
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(True, identity))
    assert status == 400 and payload["error"] == "INVALID_EXPECTED_REVISION"
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", {
        **feedback_payload(rev, identity, "completed"), "unexpected": True,
    })
    assert status == 400 and payload["error"] == "invalid_request_shape"

    status, saved = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(rev, identity, "scheduled"))
    assert status == 200 and saved["session_feedback"][0]["status"] == "scheduled"
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        rev, identity, "completed", rpe=7,
    ))
    assert status == 409 and payload["error"] == "conflict"
    status, payload = api.post("/api/plans/99999999-9999-4999-8999-999999999999/session-feedback", feedback_payload(
        rev, identity, "completed",
    ))
    assert status == 404 and payload["error"] == "plan_not_found"


def test_feedback_rejects_unconfirmed_unknown_and_cross_plan_sessions(api):
    _saved, _plan, created = create_plan(api)
    plan_id = created["plan_id"]
    result = created["scheduling_result"]
    grouped = placements_by_session(result)
    assert any(len(items) > 1 for items in grouped.values())
    selection = next(item for item in result["conflicts"] if item["requires_alternative_selection"])
    alternatives = grouped[selection["planned_session_key"]]
    candidate_identity = {
        "session_key": alternatives[0]["session_key"],
        "alternative_id": alternatives[0]["alternative_id"],
    }

    # Candidate before explicit selection.
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        created["revision"], candidate_identity, "completed",
    ))
    assert status == 422 and payload["error"] == "PLACEMENT_NOT_CONFIRMED"

    # Pending selection decision.
    status, pending = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": [{
            "conflict_id": selection["conflict_id"],
            "status": "pending",
            "explicit_rider_confirmation": False,
        }]},
        "expected_revision": created["revision"],
    })
    assert status == 200, pending
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        pending["plan"]["revision"], candidate_identity, "completed",
    ))
    assert status == 422 and payload["error"] == "PLACEMENT_NOT_CONFIRMED"

    # Declined selection decision.
    status, declined = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": [{
            "conflict_id": selection["conflict_id"],
            "status": "declined",
            "explicit_rider_confirmation": False,
        }]},
        "expected_revision": pending["plan"]["revision"],
    })
    assert status == 200, declined
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        declined["plan"]["revision"], candidate_identity, "completed",
    ))
    assert status == 422 and payload["error"] == "PLACEMENT_NOT_CONFIRMED"

    # Select and confirm one alternative; only that placement is eligible.
    status, selected = api.post(f"/api/plans/{plan_id}/decisions", {
        "rider_decisions": {"confirmations": [{
            "conflict_id": selection["conflict_id"],
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": "2026-12-28T10:05:00Z",
            "selected_alternative_id": alternatives[0]["alternative_id"],
        }]},
        "expected_revision": declined["plan"]["revision"],
    })
    assert status == 200, selected
    status, saved = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        selected["plan"]["revision"], candidate_identity, "completed", rpe=7,
    ))
    assert status == 200, saved
    other_alt_identity = {
        "session_key": alternatives[1]["session_key"],
        "alternative_id": alternatives[1]["alternative_id"],
    }
    status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        saved["plan"]["revision"], other_alt_identity, "completed",
    ))
    assert status == 422 and payload["error"] == "PLACEMENT_NOT_CONFIRMED"

    # Unknown/assessment-placeholder/mismatched/cross-plan references are rejected.
    wrong_alt = f"{uuid4()}"
    for identity in (
        {"session_key": "start-assessment-placeholder", "alternative_id": wrong_alt},
        {"session_key": candidate_identity["session_key"], "alternative_id": wrong_alt},
        {"session_key": "unknown-session", "alternative_id": alternatives[0]["alternative_id"]},
        {"session_key": alternatives[0]["session_key"]},
        {"session_key": alternatives[0]["session_key"], "alternative_id": wrong_alt, "slot_id": wrong_alt},
        "not-an-object",
    ):
        status, payload = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
            saved["plan"]["revision"], identity, "completed",
        ))
        assert status == 422 and payload["error"] == "INVALID_SESSION_REFERENCE", (identity, payload)

    other_submission = onboard(api, make_submission(**{
        "rider_corrections.structured_experience": "Experienced with structured training",
    }))
    other_plan = make_plan(other_submission["submission_id"], **{
        "structured_experience": "Experienced with structured training",
    })
    status, other_created = api.post("/api/schedule", {
        "planning_request": other_plan,
        "rider_decisions": {"confirmations": []},
    })
    assert status == 200, other_created
    status, payload = api.post(f"/api/plans/{other_created['plan_id']}/session-feedback", feedback_payload(
        other_created["revision"], candidate_identity, "completed",
    ))
    assert status == 422 and payload["error"] == "INVALID_SESSION_REFERENCE"


def test_current_version_mutable_historical_readonly_and_adjustment_carry_forward(api):
    _saved, plan_request, created = create_plan(api)
    plan_id = created["plan_id"]
    identity = confirmed_identity(created)
    revision = created["revision"]

    status, saved = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        revision, identity, "completed", rpe=7,
    ))
    assert status == 200, saved
    v1_feedback = saved["session_feedback"]
    assert len(v1_feedback) == 1
    revision = saved["plan"]["revision"]

    # Another confirmed multi-option session gets feedback that should NOT carry
    # while the adjusted version has no matching confirmed selection.
    selected, chosen_alt, _other_alt = select_first_alternative(api, {
        **created,
        "revision": revision,
        "scheduling_result": saved["scheduling_result"],
        "current_version": saved["current_version"],
        "plan": saved["plan"],
    })
    revision = selected["plan"]["revision"]
    selected_identity = {
        "session_key": chosen_alt["session_key"],
        "alternative_id": chosen_alt["alternative_id"],
    }
    status, selected_feedback = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        revision, selected_identity, "completed", rpe=8,
    ))
    assert status == 200, selected_feedback
    revision = selected_feedback["plan"]["revision"]
    v1_feedback_before_adjust = selected_feedback["session_feedback"]
    assert len(v1_feedback_before_adjust) == 2

    # Adjust with unchanged inputs and fresh decisions. The deterministic single
    # long-ride placement remains confirmed and its feedback carries forward; the
    # multi-option selected placement becomes an unconfirmed candidate again and
    # is not carried, remaining only in version 1.
    status, adjusted = api.post("/api/schedule", {
        "planning_request": plan_request,
        "rider_decisions": {"confirmations": []},
        "plan_id": plan_id,
        "expected_revision": revision,
        "expected_version": 1,
        "change_reason": "Keep placement while raising cap later",
    })
    assert status == 200, adjusted
    assert adjusted["plan"]["current_version_number"] == 2
    carried = adjusted["session_feedback"]
    assert len(carried) == 1
    carried_record = carried[0]
    assert carried_record["session_identity"] == identity
    assert carried_record["status"] == "completed" and carried_record["rpe"] == 7
    assert carried_record["feedback_id"] != v1_feedback[0]["feedback_id"]
    assert carried_record["version_id"] == adjusted["current_version"]["version_id"]
    assert carried_record["version_number"] == 2
    assert carried_record["source_version_id"] == created["current_version"]["version_id"]
    assert carried_record["source_version_number"] == 1
    assert carried_record["created_at"] == v1_feedback[0]["created_at"]
    assert carried_record["source"] == "manual"

    status, old_version = api.get(f"/api/plans/{plan_id}/versions/1")
    assert status == 200 and old_version["read_only"] is True
    assert old_version["session_feedback"] == v1_feedback_before_adjust
    status, plan_now = api.get(f"/api/plans/{plan_id}")
    assert status == 200 and plan_now["session_feedback"] == carried

    # Editing the current version's carried feedback keeps its source version and
    # leaves the frozen version 1 record unchanged.
    status, v2_edited = api.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
        adjusted["plan"]["revision"], identity, "skipped", clear_rpe=True,
    ))
    assert status == 200, v2_edited
    v2_record = v2_edited["session_feedback"][0]
    assert v2_record["status"] == "skipped" and "rpe" not in v2_record
    assert v2_record["source_version_number"] == 1
    assert v2_record["feedback_id"] == carried_record["feedback_id"]
    status, old_again = api.get(f"/api/plans/{plan_id}/versions/1")
    assert old_again["session_feedback"] == v1_feedback_before_adjust

    # Changing the long-ride placement means the carried identity is no longer
    # confirmed in version 3; version 2 retains its feedback only.
    changed_plan = make_plan(created["current_version"]["planning_request"]["source_submission_id"], **{
        "soft_preferences.weekday_targets": {
            "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 0, "sun": 120,
        },
        "hard_constraints.long_ride_day": "sun",
    })
    status, v3 = api.post("/api/schedule", {
        "planning_request": changed_plan,
        "rider_decisions": {"confirmations": []},
        "plan_id": plan_id,
        "expected_revision": v2_edited["plan"]["revision"],
        "expected_version": 2,
        "change_reason": "Move long ride day",
    })
    assert status == 200, v3
    assert v3["plan"]["current_version_number"] == 3
    assert v3["session_feedback"] == []
    status, v2_after = api.get(f"/api/plans/{plan_id}/versions/2")
    assert status == 200 and v2_after["read_only"] is True
    assert v2_after["session_feedback"][0]["status"] == "skipped"
    assert v2_after["session_feedback"][0]["source_version_number"] == 1


def test_feedback_stale_revision_and_concurrent_writes(tmp_path):
    db_path = tmp_path / "concurrent.sqlite3"
    first = LocalApi(db_path)
    second = LocalApi(db_path)
    try:
        _saved, _plan, created = create_plan(first)
        plan_id = created["plan_id"]
        identity = confirmed_identity(created)
        expected = created["revision"]

        status, saved = first.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
            expected, identity, "completed", rpe=7,
        ))
        assert status == 200, saved

        status, conflict = second.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
            expected, identity, "missed", rpe=2,
        ))
        assert status == 409 and conflict["error"] == "conflict"
        status, current = second.get(f"/api/plans/{plan_id}")
        assert status == 200
        assert current["plan"]["revision"] == expected + 1
        assert current["session_feedback"][0]["status"] == "completed"
        assert current["session_feedback"][0]["rpe"] == 7

        # A feedback save and a concurrent decision save compete on the same revision.
        status, pending = second.post(f"/api/plans/{plan_id}/decisions", {
            "rider_decisions": {"confirmations": []},
            "expected_revision": current["plan"]["revision"],
        })
        assert status == 200, pending
        status, conflict = first.post(f"/api/plans/{plan_id}/session-feedback", feedback_payload(
            current["plan"]["revision"], identity, "skipped", clear_rpe=True,
        ))
        assert status == 409 and conflict["error"] == "conflict"
    finally:
        first.close()
        second.close()
