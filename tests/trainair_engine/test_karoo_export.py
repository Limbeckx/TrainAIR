"""Focused tests for explicit KarooMCP workout staging/export."""

from __future__ import annotations

from contextlib import asynccontextmanager
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import threading
import tomllib
import urllib.error
import urllib.request
from uuid import uuid4

import pytest

from trainair_karoo_export import (
    KAROO_AUTHOR,
    KarooConfigurationError,
    KarooMCPAdapter,
    KarooMCPConfig,
    KarooMappingError,
    KarooOutcomeUnknown,
    KarooProviderError,
    KarooMCPError,
    build_karoo_export_review,
)
from trainair_storage import SQLiteSingleRiderStore, migrate_database

ROOT = Path(__file__).resolve().parents[2]
API_PATH = ROOT / "apps" / "web" / "local_api.py"
PLAN_EXAMPLE = ROOT / "docs" / "contracts" / "examples" / "planning-request.synthetic-example.json"
SUBMISSION_FIXTURE = ROOT / "docs" / "engine" / "fixtures" / "onboarding-submission.confirmed.synthetic.json"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_api():
    spec = importlib.util.spec_from_file_location("trainair_local_api", API_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class FakeKarooAdapter:
    def __init__(
        self,
        *,
        is_configured: bool = True,
        configuration_error: KarooConfigurationError | None = None,
        authorized: bool = True,
        expires_at: object = None,
        auth_error: Exception | None = None,
        authorization_url: str = "https://api.hammerhead.io/v1/auth/oauth/authorize?response_type=code&client_id=client&state=abc",
        redirect_uri: str = "http://127.0.0.1:3001/oauth/callback",
        url_error: Exception | None = None,
        create_error: Exception | None = None,
        create_result: dict | None = None,
        create_callable=None,
    ):
        self.is_configured = is_configured
        self.configuration_error = configuration_error
        self.authorized = authorized
        self.expires_at = expires_at
        self.auth_error = auth_error
        self.authorization_url_value = authorization_url
        self.redirect_uri = redirect_uri
        self.url_error = url_error
        self.create_error = create_error
        self.create_result = create_result or {"hammerhead_workout_id": "hh-workout-123", "receipt": {"id": "hh-workout-123"}}
        self.create_callable = create_callable
        self.calls: list[tuple[str, dict]] = []

    def auth_status(self):
        self.calls.append(("hammerhead_auth_status", {}))
        if self.auth_error:
            raise self.auth_error
        return {"configured": True, "authorized": self.authorized, "expires_at": self.expires_at}

    def authorization_url(self):
        self.calls.append(("hammerhead_authorization_url", {}))
        if self.url_error:
            raise self.url_error
        return {
            "configured": True,
            "authorization_url": self.authorization_url_value,
            "redirect_uri": self.redirect_uri,
        }

    def create_workout(self, *, workout, planned_date):
        arguments = {"workout": deepcopy(workout), "planned_date": planned_date, "confirm": True}
        self.calls.append(("hammerhead_create_workout", arguments))
        if self.create_callable is not None:
            return self.create_callable(workout=workout, planned_date=planned_date)
        if self.create_error:
            raise self.create_error
        return deepcopy(self.create_result)


class ApiHarness:
    def __init__(self, db_path: Path, adapter: FakeKarooAdapter):
        self.api = load_api()
        self.db_path = db_path
        self.adapter = adapter
        self.server = self.api.create_server(port=0, db_path=db_path, karoo_adapter=adapter)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address
        self.base = f"http://{host}:{port}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def get(self, path: str):
        try:
            with urllib.request.urlopen(f"{self.base}{path}", timeout=15) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    def post(self, path: str, payload: dict):
        request = urllib.request.Request(
            f"{self.base}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))


@pytest.fixture()
def harness(tmp_path):
    item = ApiHarness(tmp_path / "karoo.sqlite3", FakeKarooAdapter())
    try:
        yield item
    finally:
        item.close()


def _schedule_and_generate(harness: ApiHarness) -> dict:
    status, saved = harness.post("/api/onboarding", load(SUBMISSION_FIXTURE))
    assert status == 200, saved
    plan = load(PLAN_EXAMPLE)
    plan["source_submission_id"] = saved["submission_id"]
    plan["soft_preferences"]["weekday_targets"] = {
        "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 0,
    }
    status, created = harness.post("/api/schedule", {
        "planning_request": plan,
        "rider_decisions": {"confirmations": []},
    })
    assert status == 200, created
    plan_id = created["plan_id"]
    status, generated = harness.post(f"/api/plans/{plan_id}/generate", {
        "expected_revision": created["revision"],
    })
    assert status == 200, generated
    status, fetched = harness.get(f"/api/plans/{plan_id}")
    assert status == 200, fetched
    generation = fetched["latest_generation"]
    workout = generation["engine_output"]["workouts"][0]
    return {
        "plan_id": plan_id,
        "plan": fetched["plan"],
        "version": fetched["current_version"],
        "generation": generation,
        "workout_id": workout["workout_id"],
        "workout": workout,
    }


def _preview(harness: ApiHarness, context: dict):
    return harness.get(
        f"/api/plans/{context['plan_id']}/versions/{context['version']['version_number']}"
        f"/workouts/{context['workout_id']}/karoo-export-preview"
    )


def _export(harness: ApiHarness, context: dict, payload: dict):
    return harness.post(
        f"/api/plans/{context['plan_id']}/versions/{context['version']['version_number']}"
        f"/workouts/{context['workout_id']}/karoo-export",
        payload,
    )


def _retry(harness: ApiHarness, context: dict, payload: dict):
    return harness.post(
        f"/api/plans/{context['plan_id']}/versions/{context['version']['version_number']}"
        f"/workouts/{context['workout_id']}/karoo-export-retry",
        payload,
    )


def _failed_context(harness: ApiHarness) -> dict:
    harness.adapter.create_error = KarooProviderError(
        "KarooMCP reported that the request could not be completed.",
        code="KAROO_PROVIDER_ERROR",
        status_code=502,
    )
    context = _schedule_and_generate(harness)
    status, preview_payload = _preview(harness, context)
    assert status == 200, preview_payload
    payload = {
        "expected_revision": context["plan"]["revision"],
        "source_hash": preview_payload["preview"]["source_hash"],
        "confirm": True,
    }
    status, failed = _export(harness, context, payload)
    assert status == 200, failed
    assert failed["export"]["status"] == "failed"
    assert failed["export"]["attempt_number"] == 1
    assert failed["export"]["retry_of_export_id"] is None
    harness.adapter.create_error = None
    return {
        "context": context,
        "preview": preview_payload["preview"],
        "failed": failed,
        "failed_export": failed["export"],
        "revision_after_fail": failed["plan"]["revision"],
    }


def _retry_payload(failed: dict, **overrides) -> dict:
    payload = {
        "expected_revision": failed["revision_after_fail"],
        "source_hash": failed["preview"]["source_hash"],
        "confirm": True,
        "failed_export_id": failed["failed_export"]["export_id"],
    }
    payload.update(overrides)
    return payload


def _source_only(context: dict):
    return (
        deepcopy(context["plan"]),
        deepcopy(context["version"]),
        deepcopy(context["generation"]),
    )


def _confirmed_for(context: dict):
    from trainair_plans import _confirmed_placements
    return _confirmed_placements(context["version"]["scheduling_result"])


def test_preview_and_export_map_exact_steady_power_duration_date_and_identity(harness):
    context = _schedule_and_generate(harness)
    expected_power = context["workout"]["steps"][0]["target"]["power_ftp_fraction"]
    expected_seconds = context["workout"]["steps"][0]["duration_seconds"]
    expected_date = next(
        session["scheduled_date"]
        for session in context["generation"]["engine_output"]["sessions"]
        if session["workout_id"] == context["workout_id"]
    )
    status, preview_payload = _preview(harness, context)
    assert status == 200, preview_payload
    preview = preview_payload["preview"]
    assert preview["planned_date"] == expected_date
    assert preview["source_steps"] == context["workout"]["steps"]
    assert preview["converted_steps"] == [{
        "type": "steady",
        "duration_seconds": expected_seconds,
        "power": expected_power,
    }]
    assert preview["karoo_workout"]["steps"] == preview["converted_steps"]
    assert preview["workout_author"] == KAROO_AUTHOR
    assert context["workout"]["name"] in preview["workout_name"]
    assert "draft/test-only" in preview["workout_name"]
    assert "draft/test-only" in preview["workout_description"]
    assert context["plan_id"] in preview["workout_description"]
    assert context["generation"]["generation_id"] in preview["workout_description"]
    assert preview["session_key"] in preview["workout_description"]
    assert context["workout_id"] in preview["workout_description"]
    assert len(preview["workout_name"]) <= 200
    assert len(preview["workout_name"].encode("utf-8")) + 1 <= 255
    assert len(preview["workout_description"].encode("utf-8")) + 1 <= 255
    assert len(preview["workout_author"].encode("utf-8")) + 1 <= 255
    assert preview["provenance"] == {"draft": True, "synthetic": True, "test_only": True}
    assert preview["source_hash"]
    assert preview["karoo_create_arguments"]["confirm"] is True
    assert preview_payload["last_known_export"] is None
    assert harness.adapter.calls == []

    # Pure mapping is deterministic and does not change flags or session status.
    plan, version, generation = _source_only(context)
    pure = build_karoo_export_review(
        plan=plan,
        version=version,
        generation=generation,
        workout_id=context["workout_id"],
        confirmed_placements=_confirmed_for(context),
    )
    assert pure == preview

    status, exported = _export(harness, context, {
        "expected_revision": context["plan"]["revision"],
        "source_hash": preview["source_hash"],
        "confirm": True,
    })
    assert status == 200, exported
    record = exported["export"]
    assert record["status"] == "staged"
    assert record["hammerhead_workout_id"] == "hh-workout-123"
    assert record["receipt"] == {"id": "hh-workout-123"}
    assert record["reviewed_payload"] == preview["karoo_workout"]
    assert record["planned_date"] == expected_date
    assert record["source_hash"] == preview["source_hash"]
    assert record["confirmed_at"]
    assert record["confirmed_revision"] == context["plan"]["revision"]
    assert record["last_known_state"] is True and record["synchronized"] is False
    assert exported["idempotent_replay"] is False
    assert exported["plan"]["revision"] == context["plan"]["revision"] + 1
    assert len(harness.adapter.calls) == 1
    call_name, arguments = harness.adapter.calls[0]
    assert call_name == "hammerhead_create_workout"
    assert arguments == preview["karoo_create_arguments"]

    # Sending changes no session status and no plan actionability/provenance flags.
    status, after = harness.get(f"/api/plans/{context['plan_id']}")
    assert status == 200
    assert after["current_version"]["scheduling_result"] == context["version"]["scheduling_result"]
    assert after["latest_generation"]["engine_output"] == context["generation"]["engine_output"]
    assert after["karoo_exports"][0]["status"] == "staged"
    assert after["current_version"]["version_id"] == context["version"]["version_id"]


@pytest.mark.parametrize(
    "mutation, expected_code",
    [
        (lambda w, s, x: w["steps"][0].update({"step_type": "intervals"}), "UNSUPPORTED_STEP_TYPE"),
        (lambda w, s, x: w["steps"][0]["target"].update({"heart_rate": 150}), "UNSUPPORTED_TARGET"),
        (lambda w, s, x: w["steps"][0].update({"target": {"power_ftp_fraction": None}}), "UNSUPPORTED_TARGET"),
        (lambda w, s, x: w["steps"][0]["target"].update({"power_ftp_fraction": 3.5}), "UNSUPPORTED_TARGET"),
        (lambda w, s, x: w["steps"][0]["target"].update({"power_ftp_fraction": float("nan")}), "UNSUPPORTED_TARGET"),
        (lambda w, s, x: w["steps"][0].pop("duration_seconds"), "MISSING_DURATION"),
        (lambda w, s, x: w["steps"][0].update({"duration_seconds": 0}), "MISSING_DURATION"),
        (lambda w, s, x: w["steps"][0].update({"unsupported_field": 1}), "UNSUPPORTED_WORKOUT_STEP"),
        (lambda w, s, x: w["steps"][0].update({"duration_seconds": 10}), "DURATION_MISMATCH"),
        (lambda w, s, x: w.update({"synthetic": False}), "DRAFT_PROVENANCE_MISSING"),
        (lambda w, s, x: w.update({"test_only": False}), "DRAFT_PROVENANCE_MISSING"),
        (lambda w, s, x: s.update({"rider_id": str(uuid4())}), "CROSS_RIDER_ACCESS"),
        (lambda w, s, x: s.update({"scheduled_date": "not-a-date"}), "KAROO_PLANNED_DATE_INVALID"),
    ],
)
def test_unsupported_workouts_fail_mapping_before_network(harness, mutation, expected_code):
    context = _schedule_and_generate(harness)
    plan, version, generation = _source_only(context)
    source_workout = next(
        item for item in generation["engine_output"]["workouts"]
        if item["workout_id"] == context["workout_id"]
    )
    source_session = next(
        item for item in generation["engine_output"]["sessions"]
        if item["workout_id"] == context["workout_id"]
    )
    mutation(source_workout, source_session, generation["engine_output"])
    with pytest.raises(KarooMappingError) as error:
        build_karoo_export_review(
            plan=plan,
            version=version,
            generation=generation,
            workout_id=context["workout_id"],
            confirmed_placements=_confirmed_for(context),
        )
    assert error.value.code == expected_code
    # Persist the unsupported draft shape; preview/export reject before network.
    connection = sqlite3.connect(harness.db_path)
    try:
        connection.execute(
            "UPDATE plan_generations SET engine_output = ? WHERE generation_id = ?",
            (json.dumps(generation["engine_output"]), context["generation"]["generation_id"]),
        )
        connection.commit()
    finally:
        connection.close()
    status, rejected_preview = _preview(harness, context)
    expected_status = 403 if expected_code == "CROSS_RIDER_ACCESS" else 422
    assert status == expected_status, rejected_preview
    assert rejected_preview["error"] == expected_code
    status, rejected_export = _export(harness, context, {
        "expected_revision": context["plan"]["revision"],
        "source_hash": "0" * 64,
        "confirm": True,
    })
    assert status == expected_status, rejected_export
    assert rejected_export["error"] == expected_code
    assert harness.adapter.calls == []
    assert harness.server.store.list_karoo_workout_exports(
        context["plan_id"], context["version"]["version_id"]
    ) == []


def test_missing_false_confirmation_and_client_payload_tampering_are_rejected(harness):
    context = _schedule_and_generate(harness)
    status, preview_payload = _preview(harness, context)
    assert status == 200
    source_hash = preview_payload["preview"]["source_hash"]
    revision = context["plan"]["revision"]
    base = {"expected_revision": revision, "source_hash": source_hash}
    for payload, expected_status in [
        (base, 422),
        ({**base, "confirm": False}, 422),
        ({**base, "confirm": "true"}, 422),
    ]:
        status, error = _export(harness, context, payload)
        assert status == expected_status, error
        assert error["error"] == "CONFIRMATION_REQUIRED"
    tampered_cases = [
        ({**base, "confirm": True, "workout": preview_payload["preview"]["karoo_workout"]}, 400),
        ({**base, "confirm": True, "planned_date": "2027-01-01"}, 400),
        ({**base, "confirm": True, "source_hash": "0" * 64}, 409),
        ({"expected_revision": revision, "source_hash": source_hash}, 422),
    ]
    for payload, expected_status in tampered_cases:
        status, error = _export(harness, context, payload)
        assert status == expected_status, error
    assert harness.adapter.calls == []


def test_stale_revision_source_hash_generation_read_only_version_and_owner_are_rejected(harness):
    context = _schedule_and_generate(harness)
    status, preview_payload = _preview(harness, context)
    assert status == 200
    source_hash = preview_payload["preview"]["source_hash"]
    revision = context["plan"]["revision"]
    # Stale revision.
    status, error = _export(harness, context, {
        "expected_revision": revision - 1,
        "source_hash": source_hash,
        "confirm": True,
    })
    assert status == 409 and error["error"] == "conflict"
    # Stale generation hash.
    connection = sqlite3.connect(harness.db_path)
    try:
        original = connection.execute(
            "SELECT scheduling_input_hash FROM plan_generations WHERE generation_id = ?",
            (context["generation"]["generation_id"],),
        ).fetchone()[0]
        connection.execute(
            "UPDATE plan_generations SET scheduling_input_hash = ? WHERE generation_id = ?",
            ("stale-input-hash", context["generation"]["generation_id"]),
        )
        connection.commit()
    finally:
        connection.close()
    status, error = _preview(harness, context)
    assert status == 409 and error["error"] == "GENERATION_STALE"
    connection = sqlite3.connect(harness.db_path)
    try:
        connection.execute(
            "UPDATE plan_generations SET scheduling_input_hash = ? WHERE generation_id = ?",
            (original, context["generation"]["generation_id"]),
        )
        connection.commit()
    finally:
        connection.close()

    # Historical/read-only version: create version 2 and try version 1.
    status, saved_two = harness.post("/api/onboarding", load(SUBMISSION_FIXTURE))
    assert status == 200
    adjusted = load(PLAN_EXAMPLE)
    adjusted["source_submission_id"] = saved_two["submission_id"]
    adjusted["soft_preferences"]["weekday_targets"] = {
        "mon": 60, "tue": 0, "wed": 0, "thu": 0, "fri": 0, "sat": 120, "sun": 0,
    }
    adjusted["hard_constraints"]["max_sessions_per_week"] = 6
    status, version_two = harness.post("/api/schedule", {
        "planning_request": adjusted,
        "rider_decisions": {"confirmations": []},
        "plan_id": context["plan_id"],
        "expected_revision": revision,
        "expected_version": 1,
        "change_reason": "Test historical version remains read-only",
    })
    assert status == 200, version_two
    status, historical = _preview(harness, context)
    assert status == 409 and historical["error"] == "READ_ONLY_VERSION"
    # Owner mismatch is rejected before any network call.
    owner_plan, owner_version, owner_generation = _source_only(context)
    owner_plan["rider_id"] = str(uuid4())
    with pytest.raises(KarooMappingError) as owner_error:
        build_karoo_export_review(
            plan=owner_plan,
            version=owner_version,
            generation=owner_generation,
            workout_id=context["workout_id"],
            confirmed_placements=_confirmed_for(context),
        )
    assert owner_error.value.code == "CROSS_RIDER_ACCESS"
    assert harness.adapter.calls == []


def test_exact_replay_is_idempotent_and_does_not_call_mcp_again(harness):
    context = _schedule_and_generate(harness)
    status, preview_payload = _preview(harness, context)
    assert status == 200
    payload = {
        "expected_revision": context["plan"]["revision"],
        "source_hash": preview_payload["preview"]["source_hash"],
        "confirm": True,
    }
    status, first = _export(harness, context, payload)
    assert status == 200 and first["export"]["status"] == "staged"
    assert len(harness.adapter.calls) == 1
    # Same exact request (old revision from before our own export) is idempotent.
    status, replay = _export(harness, context, payload)
    assert status == 200, replay
    assert replay["idempotent_replay"] is True
    assert replay["export"]["export_id"] == first["export"]["export_id"]
    assert replay["export"]["hammerhead_workout_id"] == "hh-workout-123"
    assert replay["plan"]["revision"] == first["plan"]["revision"]
    assert len(harness.adapter.calls) == 1
    # Repeating with the new current revision is also idempotent.
    status, replay_two = _export(harness, context, {
        **payload, "expected_revision": replay["plan"]["revision"],
    })
    assert status == 200 and replay_two["idempotent_replay"] is True
    assert len(harness.adapter.calls) == 1


def test_explicit_retry_after_definite_failure_records_new_attempt_and_receipt(harness):
    failed = _failed_context(harness)
    context = failed["context"]
    failed_export = failed["failed_export"]
    assert len(harness.adapter.calls) == 1
    # Repeating the normal export endpoint after a failure still only replays the failed state.
    status, replay_failed = _export(harness, context, {
        "expected_revision": failed["revision_after_fail"],
        "source_hash": failed["preview"]["source_hash"],
        "confirm": True,
    })
    assert status == 200, replay_failed
    assert replay_failed["idempotent_replay"] is True
    assert replay_failed["export"]["export_id"] == failed_export["export_id"]
    assert replay_failed["export"]["status"] == "failed"
    assert len(harness.adapter.calls) == 1

    harness.adapter.create_result = {
        "hammerhead_workout_id": "hh-retry-456",
        "receipt": {"id": "hh-retry-456", "attempt": 2},
    }
    status, retried = _retry(harness, context, _retry_payload(failed))
    assert status == 200, retried
    retry_record = retried["export"]
    assert retry_record["status"] == "staged"
    assert retry_record["attempt_number"] == 2
    assert retry_record["retry_of_export_id"] == failed_export["export_id"]
    assert retry_record["export_id"] != failed_export["export_id"]
    assert retry_record["hammerhead_workout_id"] == "hh-retry-456"
    assert retry_record["receipt"] == {"id": "hh-retry-456", "attempt": 2}
    assert retried["idempotent_replay"] is False
    assert retried["plan"]["revision"] == failed["revision_after_fail"] + 1
    assert len(harness.adapter.calls) == 2
    assert harness.adapter.calls[-1] == (
        "hammerhead_create_workout",
        failed["preview"]["karoo_create_arguments"],
    )

    # Both attempts and receipts remain stored; the failed attempt was not rewritten.
    status, fetched = harness.get(f"/api/plans/{context['plan_id']}")
    assert status == 200
    assert len(fetched["karoo_exports"]) == 2
    old_record = next(
        item for item in fetched["karoo_exports"] if item["export_id"] == failed_export["export_id"]
    )
    assert old_record["status"] == "failed"
    assert old_record["attempt_number"] == 1
    assert old_record["retry_of_export_id"] is None
    assert old_record["hammerhead_workout_id"] is None
    assert old_record["receipt"] is None
    assert old_record["error_code"] == "KAROO_PROVIDER_ERROR"
    assert fetched["current_version"]["scheduling_result"] == context["version"]["scheduling_result"]
    assert fetched["latest_generation"]["engine_output"] == context["generation"]["engine_output"]
    assert fetched["current_version"]["version_id"] == context["version"]["version_id"]

    status, preview_after = _preview(harness, context)
    assert status == 200
    assert preview_after["last_known_export"]["status"] == "staged"
    assert preview_after["last_known_export"]["attempt_number"] == 2
    assert preview_after["last_known_export"]["retry_of_export_id"] == failed_export["export_id"]
    assert preview_after["last_known_export"]["matches_current_source"] is True


def test_repeated_retry_requests_are_idempotent_without_duplicate_creation(harness):
    failed = _failed_context(harness)
    harness.adapter.create_result = {
        "hammerhead_workout_id": "hh-retry-777",
        "receipt": {"id": "hh-retry-777"},
    }
    payload = _retry_payload(failed)
    status, first = _retry(harness, failed["context"], payload)
    assert status == 200, first
    assert first["export"]["status"] == "staged"
    assert len(harness.adapter.calls) == 2
    # Double click with the exact original expected_revision replays the new attempt.
    status, replay_old = _retry(harness, failed["context"], payload)
    assert status == 200, replay_old
    assert replay_old["idempotent_replay"] is True
    assert replay_old["export"]["export_id"] == first["export"]["export_id"]
    assert replay_old["export"]["status"] == "staged"
    assert len(harness.adapter.calls) == 2
    # Repeated retry using the updated current revision also replays only.
    status, replay_new = _retry(harness, failed["context"], {
        **payload, "expected_revision": first["plan"]["revision"],
    })
    assert status == 200, replay_new
    assert replay_new["idempotent_replay"] is True
    assert replay_new["export"]["export_id"] == first["export"]["export_id"]
    assert len(harness.adapter.calls) == 2
    history = harness.server.store.list_karoo_workout_exports(
        failed["context"]["plan_id"], failed["context"]["version"]["version_id"]
    )
    assert len(history) == 2
    assert history[0]["attempt_number"] == 2
    assert history[1]["attempt_number"] == 1


def test_concurrent_retry_requests_create_only_one_new_attempt(tmp_path):
    harness = ApiHarness(tmp_path / "retry-concurrent.sqlite3", FakeKarooAdapter())
    try:
        failed = _failed_context(harness)
        context = failed["context"]
        entered = threading.Event()
        release = threading.Event()
        create_calls = []

        def blocking_create(*, workout, planned_date):
            create_calls.append((deepcopy(workout), planned_date))
            entered.set()
            assert release.wait(timeout=10)
            return {"hammerhead_workout_id": "hh-concurrent", "receipt": {"id": "hh-concurrent"}}

        harness.adapter.create_callable = blocking_create
        payload = _retry_payload(failed)
        results = {}

        def invoke(key):
            results[key] = _retry(harness, context, payload)

        first_thread = threading.Thread(target=invoke, args=("first",))
        first_thread.start()
        try:
            assert entered.wait(timeout=10)
            # While the retry is in flight, the retry endpoint replays it without another MCP call.
            status, inflight = _retry(harness, context, payload)
            assert status == 200, inflight
            assert inflight["idempotent_replay"] is True
            assert inflight["export"]["status"] == "sending"
            assert inflight["export"]["attempt_number"] == 2
            assert inflight["export"]["retry_of_export_id"] == failed["failed_export"]["export_id"]
            assert len(create_calls) == 1
            assert len(harness.adapter.calls) == 2

            # A concurrent double-click also returns the existing in-flight attempt.
            second_thread = threading.Thread(target=invoke, args=("second",))
            second_thread.start()
            second_thread.join(timeout=10)
            assert not second_thread.is_alive()
            status_second, second = results["second"]
            assert status_second == 200, second
            assert second["idempotent_replay"] is True
            assert second["export"]["export_id"] == inflight["export"]["export_id"]
            assert second["export"]["status"] in {"sending", "staged"}
            assert len(create_calls) == 1
            assert len(harness.adapter.calls) == 2
        finally:
            release.set()
            first_thread.join(timeout=10)
        assert not first_thread.is_alive()
        status_first, first = results["first"]
        assert status_first == 200, first
        assert first["export"]["status"] == "staged"
        assert first["export"]["attempt_number"] == 2
        assert len(create_calls) == 1
        assert len(harness.adapter.calls) == 2
        history = harness.server.store.list_karoo_workout_exports(
            context["plan_id"], context["version"]["version_id"]
        )
        assert len(history) == 2
        assert history[0]["export_id"] == first["export"]["export_id"]
        assert history[0]["hammerhead_workout_id"] == "hh-concurrent"
        assert history[1]["status"] == "failed"
    finally:
        harness.close()


def test_provider_timeout_during_retry_becomes_unknown_with_no_automatic_retry(harness):
    failed = _failed_context(harness)
    context = failed["context"]
    harness.adapter.create_error = KarooOutcomeUnknown(
        "Outcome unknown. KarooMCP timed out; check Hammerhead/Karoo before manual reconciliation. "
        "No automatic retry was attempted.",
        code="KAROO_TIMEOUT",
        status_code=504,
        outcome_unknown=True,
    )
    payload = _retry_payload(failed)
    status, retried = _retry(harness, context, payload)
    assert status == 200, retried
    record = retried["export"]
    assert record["status"] == "unknown"
    assert record["attempt_number"] == 2
    assert record["retry_of_export_id"] == failed["failed_export"]["export_id"]
    assert record["hammerhead_workout_id"] is None
    assert record["receipt"] is None
    assert record["error_code"] == "KAROO_TIMEOUT"
    assert "manual reconciliation" in record["error_message"].lower()
    assert len(harness.adapter.calls) == 2
    failed_row = harness.server.store.get_karoo_workout_export(
        failed["failed_export"]["export_id"]
    )
    assert failed_row["status"] == "failed" and failed_row["attempt_number"] == 1

    # Exact repeat of the same retry request replays unknown, with no another MCP call.
    status, replay = _retry(harness, context, payload)
    assert status == 200, replay
    assert replay["idempotent_replay"] is True
    assert replay["export"]["export_id"] == record["export_id"]
    assert replay["export"]["status"] == "unknown"
    assert len(harness.adapter.calls) == 2
    # Normal export replay of unknown also never invokes MCP again.
    status, normal_replay = _export(harness, context, {
        "expected_revision": retried["plan"]["revision"],
        "source_hash": failed["preview"]["source_hash"],
        "confirm": True,
    })
    assert status == 200, normal_replay
    assert normal_replay["idempotent_replay"] is True
    assert normal_replay["export"]["status"] == "unknown"
    assert len(harness.adapter.calls) == 2

    # A new retry targeting the latest unknown attempt is blocked with zero MCP calls.
    status, blocked = _retry(harness, context, {
        "expected_revision": retried["plan"]["revision"],
        "source_hash": failed["preview"]["source_hash"],
        "confirm": True,
        "failed_export_id": record["export_id"],
    })
    assert status == 409, blocked
    assert blocked["error"] == "KAROO_RETRY_NOT_FAILED"
    assert "manual reconciliation" in json.dumps(blocked).lower()
    status, missing_id = _retry(harness, context, {
        "expected_revision": retried["plan"]["revision"],
        "source_hash": failed["preview"]["source_hash"],
        "confirm": True,
    })
    assert status == 400 and missing_id["error"] == "FAILED_EXPORT_ID_REQUIRED"
    assert len(harness.adapter.calls) == 2
    assert len(harness.server.store.list_karoo_workout_exports(
        context["plan_id"], context["version"]["version_id"]
    )) == 2


def test_unknown_staged_and_inflight_exports_cannot_use_retry_path_and_repeats_replay(harness):
    # Succeeded/staged initial export: retry blocked, exact export repeat replays.
    context = _schedule_and_generate(harness)
    status, preview_payload = _preview(harness, context)
    assert status == 200
    export_payload = {
        "expected_revision": context["plan"]["revision"],
        "source_hash": preview_payload["preview"]["source_hash"],
        "confirm": True,
    }
    status, staged = _export(harness, context, export_payload)
    assert status == 200 and staged["export"]["status"] == "staged"
    assert len(harness.adapter.calls) == 1
    status, replay_staged = _export(harness, context, {
        **export_payload, "expected_revision": staged["plan"]["revision"],
    })
    assert status == 200 and replay_staged["idempotent_replay"] is True
    assert replay_staged["export"]["status"] == "staged"
    assert len(harness.adapter.calls) == 1
    status, blocked_staged = _retry(harness, context, {
        "expected_revision": staged["plan"]["revision"],
        "source_hash": preview_payload["preview"]["source_hash"],
        "confirm": True,
        "failed_export_id": staged["export"]["export_id"],
    })
    assert status == 409 and blocked_staged["error"] == "KAROO_RETRY_NOT_FAILED"
    assert len(harness.adapter.calls) == 1
    assert len(harness.server.store.list_karoo_workout_exports(
        context["plan_id"], context["version"]["version_id"]
    )) == 1

    # Unknown initial export: retry blocked with zero MCP calls and explicit guidance.
    harness.adapter.create_error = KarooOutcomeUnknown(
        "Outcome unknown. KarooMCP timed out; check Hammerhead/Karoo before manual reconciliation. "
        "No automatic retry was attempted.",
        code="KAROO_TIMEOUT",
        status_code=504,
        outcome_unknown=True,
    )
    unknown_context = _schedule_and_generate(harness)
    status, unknown_preview = _preview(harness, unknown_context)
    assert status == 200
    calls_before_unknown = len(harness.adapter.calls)
    status, unknown_result = _export(harness, unknown_context, {
        "expected_revision": unknown_context["plan"]["revision"],
        "source_hash": unknown_preview["preview"]["source_hash"],
        "confirm": True,
    })
    assert status == 200 and unknown_result["export"]["status"] == "unknown"
    calls_after_unknown = len(harness.adapter.calls)
    assert calls_after_unknown == calls_before_unknown + 1
    status, blocked_unknown = _retry(harness, unknown_context, {
        "expected_revision": unknown_result["plan"]["revision"],
        "source_hash": unknown_preview["preview"]["source_hash"],
        "confirm": True,
        "failed_export_id": unknown_result["export"]["export_id"],
    })
    assert status == 409 and blocked_unknown["error"] == "KAROO_RETRY_NOT_FAILED"
    assert "manual reconciliation" in json.dumps(blocked_unknown).lower()
    assert len(harness.adapter.calls) == calls_after_unknown
    assert len(harness.server.store.list_karoo_workout_exports(
        unknown_context["plan_id"], unknown_context["version"]["version_id"]
    )) == 1

    # In-flight initial export: retry blocked and exact repeat replays sending, one MCP call.
    harness.adapter.create_error = None
    entered = threading.Event()
    release = threading.Event()
    create_calls = []

    def blocking_create(*, workout, planned_date):
        create_calls.append((deepcopy(workout), planned_date))
        entered.set()
        assert release.wait(timeout=10)
        return {"hammerhead_workout_id": "hh-inflight", "receipt": {"id": "hh-inflight"}}

    harness.adapter.create_callable = blocking_create
    inflight_context = _schedule_and_generate(harness)
    status, inflight_preview = _preview(harness, inflight_context)
    assert status == 200
    inflight_payload = {
        "expected_revision": inflight_context["plan"]["revision"],
        "source_hash": inflight_preview["preview"]["source_hash"],
        "confirm": True,
    }
    results = {}
    thread = threading.Thread(
        target=lambda: results.setdefault("first", _export(harness, inflight_context, inflight_payload))
    )
    thread.start()
    try:
        assert entered.wait(timeout=10)
        sending_rows = [
            item for item in harness.server.store.list_karoo_workout_exports(
                inflight_context["plan_id"], inflight_context["version"]["version_id"]
            ) if item["status"] == "sending"
        ]
        assert len(sending_rows) == 1 and sending_rows[0]["attempt_number"] == 1
        status, replay_inflight = _export(harness, inflight_context, inflight_payload)
        assert status == 200 and replay_inflight["idempotent_replay"] is True
        assert replay_inflight["export"]["status"] == "sending"
        assert replay_inflight["export"]["export_id"] == sending_rows[0]["export_id"]
        status, blocked_inflight = _retry(harness, inflight_context, {
            "expected_revision": inflight_context["plan"]["revision"] + 1,
            "source_hash": inflight_preview["preview"]["source_hash"],
            "confirm": True,
            "failed_export_id": sending_rows[0]["export_id"],
        })
        assert status == 409 and blocked_inflight["error"] == "KAROO_RETRY_NOT_FAILED"
        assert len(create_calls) == 1
    finally:
        release.set()
        thread.join(timeout=10)
    assert not thread.is_alive()
    status, first = results["first"]
    assert status == 200 and first["export"]["status"] == "staged"
    assert first["export"]["attempt_number"] == 1
    assert len(create_calls) == 1
    assert len(harness.server.store.list_karoo_workout_exports(
        inflight_context["plan_id"], inflight_context["version"]["version_id"]
    )) == 1


def test_retry_requires_confirmation_valid_revision_reviewed_hash_and_no_client_payload(harness):
    failed = _failed_context(harness)
    context = failed["context"]
    base = _retry_payload(failed)
    cases = [
        ({key: value for key, value in base.items() if key != "failed_export_id"}, 400, "FAILED_EXPORT_ID_REQUIRED"),
        ({**base, "failed_export_id": None}, 400, "FAILED_EXPORT_ID_REQUIRED"),
        ({key: value for key, value in base.items() if key != "confirm"}, 422, "CONFIRMATION_REQUIRED"),
        ({**base, "confirm": False}, 422, "CONFIRMATION_REQUIRED"),
        ({**base, "confirm": "true"}, 422, "CONFIRMATION_REQUIRED"),
        ({**base, "source_hash": "0" * 64}, 409, "SOURCE_HASH_MISMATCH"),
        ({**base, "expected_revision": failed["revision_after_fail"] - 1}, 409, "conflict"),
        ({**base, "workout": failed["preview"]["karoo_workout"]}, 400, "invalid_request_shape"),
        ({**base, "planned_date": "2027-01-01"}, 400, "invalid_request_shape"),
        ({**base, "failed_export_id": ""}, 400, "INVALID_FAILED_EXPORT_ID"),
        ({**base, "failed_export_id": "not-this-attempt"}, 409, "KAROO_RETRY_NOT_AVAILABLE"),
    ]
    for payload, expected_status, expected_code in cases:
        status, error = _retry(harness, context, payload)
        assert status == expected_status, (payload, error)
        assert error["error"] == expected_code, (payload, error)
    assert len(harness.adapter.calls) == 1
    assert len(harness.server.store.list_karoo_workout_exports(
        context["plan_id"], context["version"]["version_id"]
    )) == 1
    status, fetched = harness.get(f"/api/plans/{context['plan_id']}")
    assert status == 200
    assert fetched["plan"]["revision"] == failed["revision_after_fail"]


def test_provider_failure_is_failed_safe_and_never_retried(harness):
    harness.adapter.create_error = KarooProviderError(
        "KarooMCP reported that the request could not be completed.",
        code="KAROO_PROVIDER_ERROR",
        status_code=502,
    )
    context = _schedule_and_generate(harness)
    status, preview_payload = _preview(harness, context)
    assert status == 200
    payload = {
        "expected_revision": context["plan"]["revision"],
        "source_hash": preview_payload["preview"]["source_hash"],
        "confirm": True,
    }
    status, result = _export(harness, context, payload)
    assert status == 200, result
    assert result["export"]["status"] == "failed"
    assert result["export"]["error_code"] == "KAROO_PROVIDER_ERROR"
    assert result["export"]["hammerhead_workout_id"] is None
    assert len(harness.adapter.calls) == 1
    # Exact repeat does not retry.
    status, replay = _export(harness, context, {**payload, "expected_revision": result["plan"]["revision"]})
    assert status == 200 and replay["idempotent_replay"] is True
    assert replay["export"]["status"] == "failed"
    assert len(harness.adapter.calls) == 1


def test_timeout_or_ambiguous_outcome_is_unknown_and_warns_before_retry(harness):
    harness.adapter.create_error = KarooOutcomeUnknown(
        "Outcome unknown. KarooMCP timed out; check Hammerhead before retrying.",
        code="KAROO_TIMEOUT",
        status_code=504,
        outcome_unknown=True,
    )
    context = _schedule_and_generate(harness)
    status, preview_payload = _preview(harness, context)
    assert status == 200
    payload = {
        "expected_revision": context["plan"]["revision"],
        "source_hash": preview_payload["preview"]["source_hash"],
        "confirm": True,
    }
    status, result = _export(harness, context, payload)
    assert status == 200, result
    record = result["export"]
    assert record["status"] == "unknown"
    assert record["error_code"] == "KAROO_TIMEOUT"
    assert "check Hammerhead" in record["error_message"]
    assert "retry" in record["error_message"]
    # Preview exposes only last-known state; replay never invokes MCP again.
    status, preview_after = _preview(harness, context)
    assert status == 200
    assert preview_after["last_known_export"]["status"] == "unknown"
    assert preview_after["last_known_export"]["matches_current_source"] is True
    status, replay = _export(harness, context, {**payload, "expected_revision": result["plan"]["revision"]})
    assert status == 200 and replay["idempotent_replay"] is True
    assert replay["export"]["status"] == "unknown"
    assert len(harness.adapter.calls) == 1


def test_restart_persists_last_known_export_and_marks_interrupted_sending_unknown(tmp_path):
    db_path = tmp_path / "restart.sqlite3"
    first = ApiHarness(db_path, FakeKarooAdapter())
    try:
        context = _schedule_and_generate(first)
        status, preview_payload = _preview(first, context)
        assert status == 200
        status, exported = _export(first, context, {
            "expected_revision": context["plan"]["revision"],
            "source_hash": preview_payload["preview"]["source_hash"],
            "confirm": True,
        })
        assert status == 200 and exported["export"]["status"] == "staged"
        revision_after = exported["plan"]["revision"]
    finally:
        first.close()
    second = ApiHarness(db_path, FakeKarooAdapter())
    try:
        status, fetched = second.get(f"/api/plans/{context['plan_id']}")
        assert status == 200
        assert fetched["plan"]["revision"] == revision_after
        assert fetched["latest_generation"]["engine_output"] == context["generation"]["engine_output"]
        assert fetched["karoo_exports"][0]["status"] == "staged"
        assert fetched["karoo_exports"][0]["hammerhead_workout_id"] == "hh-workout-123"
        status, preview_after = second.get(
            f"/api/plans/{context['plan_id']}/versions/{context['version']['version_number']}"
            f"/workouts/{context['workout_id']}/karoo-export-preview"
        )
        assert status == 200
        assert preview_after["last_known_export"]["status"] == "staged"
        # Simulate an interrupted in-flight attempt: reopen the store -> unknown.
        store = SQLiteSingleRiderStore(db_path)
        try:
            store.begin_karoo_workout_export(context["plan_id"], revision_after, export={
                "export_id": "interrupted-export",
                "plan_id": context["plan_id"],
                "version_id": context["version"]["version_id"],
                "version_number": context["version"]["version_number"],
                "generation_id": context["generation"]["generation_id"],
                "rider_id": context["plan"]["rider_id"],
                "session_key": preview_after["preview"]["session_key"],
                "session_id": preview_after["preview"]["session_id"],
                "workout_id": context["workout_id"],
                "source_hash": "another-source-hash",
                "reviewed_payload": preview_after["preview"]["karoo_workout"],
                "planned_date": preview_after["preview"]["planned_date"],
                "provenance": {"draft": True, "synthetic": True, "test_only": True},
                "status": "sending",
                "confirmed_at": "2026-12-29T10:00:00Z",
                "confirmed_revision": revision_after,
                "hammerhead_workout_id": None,
                "receipt": None,
                "error_code": None,
                "error_message": None,
                "created_at": "2026-12-29T10:00:00Z",
                "updated_at": "2026-12-29T10:00:00Z",
            })
        finally:
            store.close()
    finally:
        second.close()
    reopened = SQLiteSingleRiderStore(db_path)
    try:
        interrupted = reopened.get_karoo_workout_export("interrupted-export")
        assert interrupted["status"] == "unknown"
        assert interrupted["error_code"] == "KAROO_EXPORT_INTERRUPTED"
    finally:
        reopened.close()


def test_migration_005_to_006_preserves_legacy_export_and_packaged_migrations_are_applied(tmp_path):
    migration_005_dir = tmp_path / "migrations_005"
    migration_005_dir.mkdir()
    for name in (
        "001_initial.sql",
        "002_indexes.sql",
        "003_session_feedback.sql",
        "004_plan_generations.sql",
        "005_karoo_workout_exports.sql",
    ):
        shutil.copyfile(ROOT / "migrations" / name, migration_005_dir / name)
    database = tmp_path / "migrate.sqlite3"
    assert migrate_database(database, migrations_dir=migration_005_dir) == [1, 2, 3, 4, 5]
    connection = sqlite3.connect(database)
    try:
        connection.execute(
            "INSERT INTO karoo_workout_exports ("
            "export_id, plan_id, version_id, version_number, generation_id, rider_id, "
            "session_key, session_id, workout_id, source_hash, reviewed_payload, planned_date, "
            "provenance, status, confirmed_at, confirmed_revision, hammerhead_workout_id, receipt, "
            "error_code, error_message, created_at, updated_at"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "legacy-export",
                "plan-1",
                "version-1",
                1,
                "gen-1",
                "rider-1",
                "session-a",
                "session-1",
                "workout-1",
                "hash-1",
                json.dumps({"name": "legacy"}),
                "2027-01-04",
                json.dumps({"draft": True, "synthetic": True, "test_only": True}),
                "failed",
                "2026-12-29T10:00:00Z",
                3,
                None,
                None,
                "KAROO_PROVIDER_ERROR",
                "safe failure",
                "2026-12-29T10:00:00Z",
                "2026-12-29T10:00:00Z",
            ),
        )
        connection.commit()
        assert "idx_karoo_workout_exports_source" in {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        assert [row[0] for row in connection.execute("SELECT version FROM schema_version ORDER BY version")] == [
            1, 2, 3, 4, 5,
        ]
    finally:
        connection.close()

    assert migrate_database(database) == [6]
    assert migrate_database(database) == []
    connection = sqlite3.connect(database)
    try:
        assert [row[0] for row in connection.execute("SELECT version FROM schema_version ORDER BY version")] == [
            1, 2, 3, 4, 5, 6,
        ]
        indexes = {
            row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        }
        assert "idx_karoo_workout_exports_source" not in indexes
        assert {
            "idx_karoo_workout_exports_initial_source",
            "idx_karoo_workout_exports_retry_of",
            "idx_karoo_workout_exports_attempt",
        } <= indexes
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(karoo_workout_exports)")
        }
        assert {"attempt_number", "retry_of_export_id"} <= columns
    finally:
        connection.close()

    store = SQLiteSingleRiderStore(database)
    try:
        assert store.schema_versions() == [1, 2, 3, 4, 5, 6]
        legacy = store.get_karoo_workout_export("legacy-export")
        assert legacy["status"] == "failed"
        assert legacy["attempt_number"] == 1
        assert legacy["retry_of_export_id"] is None
        assert legacy["hammerhead_workout_id"] is None
        assert legacy["receipt"] is None
        assert legacy["error_code"] == "KAROO_PROVIDER_ERROR"
    finally:
        store.close()
    # Directly verify the 006 partial unique indexes enforce one initial attempt,
    # one retry per failed attempt and unique attempt numbers per source.
    def insert_export(connection, export_id, attempt_number, retry_of):
        connection.execute(
            "INSERT INTO karoo_workout_exports ("
            "export_id, plan_id, version_id, version_number, generation_id, rider_id, "
            "session_key, session_id, workout_id, source_hash, reviewed_payload, planned_date, "
            "provenance, status, confirmed_at, confirmed_revision, hammerhead_workout_id, receipt, "
            "error_code, error_message, created_at, updated_at, attempt_number, retry_of_export_id"
            ") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                export_id,
                "plan-1",
                "version-1",
                1,
                "gen-1",
                "rider-1",
                "session-a",
                "session-1",
                "workout-1",
                "hash-1",
                json.dumps({"name": "legacy"}),
                "2027-01-04",
                json.dumps({"draft": True, "synthetic": True, "test_only": True}),
                "staged",
                "2026-12-29T12:00:00Z",
                3,
                "hh-retry",
                json.dumps({"id": "hh-retry"}),
                None,
                None,
                "2026-12-29T12:00:00Z",
                "2026-12-29T12:00:00Z",
                attempt_number,
                retry_of,
            ),
        )

    connection = sqlite3.connect(database)
    try:
        insert_export(connection, "retry-1", 2, "legacy-export")
        connection.commit()
    finally:
        connection.close()
    for duplicate_export_id, attempt_number, retry_of in [
        ("retry-2", 3, "legacy-export"),
        ("initial-2", 2, None),
        ("attempt-dup", 1, "other-parent"),
    ]:
        connection = sqlite3.connect(database)
        try:
            with pytest.raises(sqlite3.IntegrityError):
                insert_export(connection, duplicate_export_id, attempt_number, retry_of)
        finally:
            connection.close()
    reopened = SQLiteSingleRiderStore(database)
    try:
        latest = reopened.get_karoo_workout_export_for_source(
            "plan-1", "version-1", "gen-1", "session-a", "session-1", "workout-1", "hash-1"
        )
        assert latest["export_id"] == "retry-1"
        assert latest["attempt_number"] == 2
        assert latest["retry_of_export_id"] == "legacy-export"
        assert latest["status"] == "staged"
    finally:
        reopened.close()
    # Fresh packaged migrations also apply exactly once through 006.
    fresh_database = tmp_path / "fresh.sqlite3"
    assert migrate_database(fresh_database) == [1, 2, 3, 4, 5, 6]
    assert migrate_database(fresh_database) == []


def test_restart_recovery_marks_inflight_retry_unknown_without_automatic_retry(tmp_path):
    db_path = tmp_path / "retry-restart.sqlite3"
    first = ApiHarness(db_path, FakeKarooAdapter())
    try:
        failed = _failed_context(first)
        context = failed["context"]
        old_failed = failed["failed_export"]
        export = deepcopy(old_failed)
        export.update({
            "export_id": "retry-interrupted",
            "status": "sending",
            "confirmed_at": "2026-12-29T12:00:00.000Z",
            "confirmed_revision": failed["revision_after_fail"],
            "hammerhead_workout_id": None,
            "receipt": None,
            "error_code": None,
            "error_message": None,
            "created_at": "2026-12-29T12:00:00.000Z",
            "updated_at": "2026-12-29T12:00:00.000Z",
            "retry_of_export_id": old_failed["export_id"],
        })
        calls_before = len(first.adapter.calls)
    finally:
        first.close()
    store = SQLiteSingleRiderStore(db_path)
    try:
        store.begin_karoo_workout_export_retry(
            context["plan_id"],
            failed["revision_after_fail"],
            failed_export_id=old_failed["export_id"],
            export=export,
        )
        sending = store.get_karoo_workout_export("retry-interrupted")
        assert sending["status"] == "sending" and sending["attempt_number"] == 2
    finally:
        store.close()
    reopened = SQLiteSingleRiderStore(db_path)
    try:
        recovered = reopened.get_karoo_workout_export("retry-interrupted")
        assert recovered["status"] == "unknown"
        assert recovered["error_code"] == "KAROO_EXPORT_INTERRUPTED"
        assert "manual reconciliation" in recovered["error_message"].lower()
        assert "No automatic retry" in recovered["error_message"]
        assert recovered["attempt_number"] == 2
        assert recovered["retry_of_export_id"] == old_failed["export_id"]
        old_record = reopened.get_karoo_workout_export(old_failed["export_id"])
        assert old_record["status"] == "failed"
        assert old_record["attempt_number"] == 1
        assert old_record["retry_of_export_id"] is None
        assert len(reopened.list_karoo_workout_exports(
            context["plan_id"], context["version"]["version_id"]
        )) == 2
    finally:
        reopened.close()
    assert calls_before == 1


def test_auth_endpoints_never_expose_bearer_key(harness):
    status, auth = harness.get("/api/karoo/auth-status")
    assert status == 200 and auth == {"configured": True, "authorized": True, "expires_at": None}
    status, url = harness.get("/api/karoo/authorization-url")
    assert status == 200
    assert url["configured"] is True
    assert url["authorization_url"].startswith("https://api.hammerhead.io/")
    assert "secret" not in json.dumps(auth).lower()
    assert "secret" not in json.dumps(url).lower()
    assert harness.adapter.calls == [
        ("hammerhead_auth_status", {}),
        ("hammerhead_authorization_url", {}),
    ]


def test_unconfigured_auth_endpoint_reports_not_configured_without_network(tmp_path):
    adapter = FakeKarooAdapter(is_configured=False)
    harness = ApiHarness(tmp_path / "unconfigured.sqlite3", adapter)
    try:
        status, auth = harness.get("/api/karoo/auth-status")
        assert status == 200 and auth == {"configured": False, "authorized": False, "expires_at": None}
        status, url = harness.get("/api/karoo/authorization-url")
        assert status == 503 and url["error"] == "KAROO_NOT_CONFIGURED"
        assert adapter.calls == []
    finally:
        harness.close()


# --- KarooMCP adapter tests ---

def _actual_like_tools():
    return {
        "tools": [
            {"name": "hammerhead_auth_status", "inputSchema": {"type": "object", "properties": {}}},
            {"name": "hammerhead_authorization_url", "inputSchema": {"type": "object", "properties": {}}},
            {
                "name": "hammerhead_create_workout",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "workout": {"$ref": "#/$defs/Workout"},
                        "planned_date": {"type": "string", "format": "date"},
                        "confirm": {"type": "boolean", "default": False},
                    },
                    "required": ["workout", "planned_date"],
                    "$defs": {
                        "Workout": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "description": {"type": "string"},
                                "author": {"type": "string"},
                                "steps": {
                                    "type": "array",
                                    "minItems": 1,
                                    "items": {
                                        "oneOf": [{"$ref": "#/$defs/Steady"}],
                                        "discriminator": {
                                            "propertyName": "type",
                                            "mapping": {"steady": "#/$defs/Steady"},
                                        },
                                    },
                                },
                            },
                            "required": ["name", "steps"],
                        },
                        "Steady": {
                            "type": "object",
                            "properties": {
                                "type": {"const": "steady"},
                                "duration_seconds": {"type": "integer"},
                                "power": {"anyOf": [{"type": "number"}, {"type": "null"}]},
                            },
                            "required": ["type", "duration_seconds"],
                        },
                    },
                },
            },
        ]
    }


class FakeMcpSession:
    def __init__(self, tools=None, responses=None, error=None, delay=0.0):
        self.tools = tools if tools is not None else _actual_like_tools()
        self.responses = list(responses or [])
        self.error = error
        self.delay = delay
        self.initialized = False
        self.listed = False
        self.calls = []

    async def initialize(self):
        self.initialized = True

    async def list_tools(self):
        self.listed = True
        return deepcopy(self.tools)

    async def call_tool(self, name, arguments):
        import asyncio
        self.calls.append((name, deepcopy(arguments)))
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return deepcopy(self.responses.pop(0))


def _adapter(session, *, api_key="super-secret-bearer-key", timeout=1.0):
    @asynccontextmanager
    async def factory(_config):
        yield session
    config = KarooMCPConfig(
        url="http://karoo-mcp.test:3001/mcp",
        api_key=api_key,
        timeout_seconds=timeout,
    )
    return KarooMCPAdapter(config, session_factory=factory)


def test_adapter_initializes_discovers_tools_and_parses_text_content():
    session = FakeMcpSession(responses=[{
        "isError": False,
        "structuredContent": None,
        "content": [{"type": "text", "text": json.dumps({"id": "hh-1", "idempotent_replay": False})}],
    }])
    adapter = _adapter(session)
    result = adapter.create_workout(workout={"name": "n", "steps": []}, planned_date="2027-01-05")
    assert session.initialized is True
    assert session.listed is True
    assert session.calls == [(
        "hammerhead_create_workout",
        {"workout": {"name": "n", "steps": []}, "planned_date": "2027-01-05", "confirm": True},
    )]
    assert result["hammerhead_workout_id"] == "hh-1"
    assert result["receipt"] == {"id": "hh-1", "idempotent_replay": False}


def test_adapter_parses_structured_content_and_auth_responses_without_key_leak():
    session = FakeMcpSession(responses=[
        {"structuredContent": {"authorized": True, "expires_at": 1_900_000_000}, "content": []},
        {"structuredContent": {
            "authorization_url": "https://api.hammerhead.io/v1/auth/oauth/authorize?state=x",
            "redirect_uri": "http://127.0.0.1:3001/oauth/callback",
        }, "content": []},
    ])
    adapter = _adapter(session)
    assert adapter.auth_status() == {"configured": True, "authorized": True, "expires_at": 1_900_000_000}
    url = adapter.authorization_url()
    assert url["authorization_url"].startswith("https://api.hammerhead.io/")
    assert "super-secret-bearer-key" not in json.dumps(url)
    assert "super-secret-bearer-key" not in repr(adapter.config)
    assert "super-secret-bearer-key" not in str(adapter.config)


def test_adapter_schema_validation_accepts_actual_karoo_mcp_01444a1_tool_snapshot():
    fixture = ROOT / "tests" / "trainair_engine" / "fixtures" / "karoo_mcp_tools_01444a1.json"
    tools = load(fixture)
    assert {tool["name"] for tool in tools["tools"]} == {
        "hammerhead_auth_status",
        "hammerhead_authorization_url",
        "hammerhead_create_workout",
        "hammerhead_update_workout",
        "hammerhead_delete_workout",
    }
    KarooMCPAdapter._validate_tool_schemas(tools)
    create = next(tool for tool in tools["tools"] if tool["name"] == "hammerhead_create_workout")
    assert create["inputSchema"]["required"] == ["workout", "planned_date"]
    steady = create["inputSchema"]["$defs"]["Steady"]
    assert steady["properties"]["type"]["const"] == "steady"
    assert steady["properties"]["duration_seconds"]["type"] == "integer"
    assert steady["properties"]["power"]["anyOf"][0]["type"] == "number"


def test_adapter_rejects_missing_or_malformed_tool_discovery():
    missing = _actual_like_tools()
    missing["tools"] = [tool for tool in missing["tools"] if tool["name"] != "hammerhead_create_workout"]
    session = FakeMcpSession(tools=missing)
    with pytest.raises(KarooMCPError) as error:
        _adapter(session).auth_status()
    assert error.value.code == "KAROO_TOOL_MISSING"

    malformed = FakeMcpSession(tools={"tools": [{"name": "hammerhead_auth_status"}]})
    with pytest.raises(KarooMCPError) as error:
        _adapter(malformed).auth_status()
    assert error.value.code == "KAROO_TOOL_DISCOVERY_INVALID"

    unsupported = _actual_like_tools()
    unsupported["tools"][2]["inputSchema"]["$defs"]["Steady"]["properties"]["type"]["const"] = "free_ride"
    with pytest.raises(KarooMCPError) as error:
        _adapter(FakeMcpSession(tools=unsupported)).auth_status()
    assert error.value.code == "KAROO_TOOL_SCHEMA_UNSUPPORTED"

    malformed_list = FakeMcpSession(tools={})
    with pytest.raises(KarooMCPError) as error:
        _adapter(malformed_list).auth_status()
    assert error.value.code == "KAROO_TOOL_DISCOVERY_INVALID"


@pytest.mark.parametrize(
    "result, expected_code",
    [
        ({"content": [{"type": "text", "text": "not json"}]}, "KAROO_MALFORMED_RESPONSE"),
        ({"content": [{"type": "text", "text": "[1, 2]"}]}, "KAROO_MALFORMED_RESPONSE"),
        ({"content": []}, "KAROO_MALFORMED_RESPONSE"),
        ({"structuredContent": ["bad"], "content": []}, "KAROO_MALFORMED_RESPONSE"),
        (
            {"content": [{"type": "text", "text": json.dumps({"no_id": True})}]},
            "KAROO_AMBIGUOUS_RECEIPT",
        ),
    ],
)
def test_adapter_rejects_malformed_or_ambiguous_responses(result, expected_code):
    session = FakeMcpSession(responses=[result])
    with pytest.raises(KarooMCPError) as error:
        _adapter(session).create_workout(workout={"name": "n", "steps": []}, planned_date="2027-01-05")
    assert error.value.code == expected_code
    if expected_code != "KAROO_AMBIGUOUS_RECEIPT":
        assert isinstance(error.value, KarooOutcomeUnknown)
        assert error.value.outcome_unknown is True
        assert "check hammerhead" in str(error.value).lower()


def test_adapter_provider_errors_and_ambiguous_retry_guidance_are_classified_safely():
    provider_session = FakeMcpSession(responses=[{
        "isError": True,
        "content": [{"type": "text", "text": "Hammerhead API request failed: 422 (secret super-secret-bearer-key)"}],
    }])
    with pytest.raises(KarooProviderError) as error:
        _adapter(provider_session).create_workout(workout={"name": "n", "steps": []}, planned_date="2027-01-05")
    assert error.value.code == "KAROO_PROVIDER_ERROR"
    assert "super-secret-bearer-key" not in str(error.value)

    unknown_session = FakeMcpSession(responses=[{
        "isError": True,
        "content": [{"type": "text", "text": "Check Hammerhead before retrying"}],
    }])
    with pytest.raises(KarooOutcomeUnknown) as error:
        _adapter(unknown_session).create_workout(workout={"name": "n", "steps": []}, planned_date="2027-01-05")
    assert error.value.code == "KAROO_OUTCOME_UNKNOWN"
    assert "super-secret-bearer-key" not in str(error.value)


def test_adapter_timeout_on_create_is_unknown_without_retry():
    session = FakeMcpSession(delay=0.2, responses=[{
        "content": [{"type": "text", "text": json.dumps({"id": "late"})}],
    }])
    adapter = _adapter(session, timeout=0.02)
    with pytest.raises(KarooOutcomeUnknown) as error:
        adapter.create_workout(workout={"name": "n", "steps": []}, planned_date="2027-01-05")
    assert error.value.code == "KAROO_TIMEOUT"
    assert "Check Hammerhead" in str(error.value)
    assert len(session.calls) == 1


def test_adapter_rejects_malformed_auth_status_and_authorization_urls():
    with pytest.raises(KarooMCPError) as error:
        _adapter(FakeMcpSession(responses=[{
            "content": [{"type": "text", "text": json.dumps({"authorized": "yes"})}]
        }])).auth_status()
    assert error.value.code == "KAROO_MALFORMED_RESPONSE"
    for bad_expiry in (float("nan"), float("inf"), 1e20):
        with pytest.raises(KarooMCPError) as error:
            _adapter(FakeMcpSession(responses=[{
                "content": [{"type": "text", "text": json.dumps({
                    "authorized": True, "expires_at": bad_expiry
                })}]
            }])).auth_status()
        assert error.value.code == "KAROO_MALFORMED_RESPONSE"
    with pytest.raises(KarooMCPError) as error:
        _adapter(FakeMcpSession(responses=[{
            "content": [{"type": "text", "text": json.dumps({
                "authorization_url": "javascript:alert(1)", "redirect_uri": "http://127.0.0.1/cb"
            })}]
        }])).authorization_url()
    assert error.value.code == "KAROO_MALFORMED_RESPONSE"


def test_adapter_default_opened_session_uses_official_client_and_bearer_header(monkeypatch):
    import trainair_karoo_export as module

    recorder = {"headers": None, "url": None, "initialized": False, "listed": False}

    class FakeAsyncClient:
        def __init__(self, *, headers=None, timeout=None):
            recorder["headers"] = dict(headers or {})

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

    class FakeStreamContext:
        async def __aenter__(self):
            return (object(), object(), None)

        async def __aexit__(self, *_args):
            return False

    class FakeSession:
        def __init__(self, _read, _write):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def initialize(self):
            recorder["initialized"] = True

        async def list_tools(self):
            recorder["listed"] = True
            return _actual_like_tools()

        async def call_tool(self, name, arguments):
            assert name == "hammerhead_auth_status" and arguments == {}
            return {"content": [{"type": "text", "text": json.dumps({"authorized": False, "expires_at": None})}]}

    def fake_streamable(url, **kwargs):
        recorder["url"] = url
        assert kwargs["http_client"] is not None
        return FakeStreamContext()

    monkeypatch.setattr(module.httpx, "AsyncClient", FakeAsyncClient)
    monkeypatch.setattr(module, "streamable_http_client", fake_streamable)
    monkeypatch.setattr(module, "ClientSession", FakeSession)
    config = KarooMCPConfig(url="http://karoo-mcp.test:3001/mcp/", api_key="real-test-bearer-token")
    adapter = KarooMCPAdapter(config)
    status = adapter.auth_status()
    assert status == {"configured": True, "authorized": False, "expires_at": None}
    assert recorder["headers"] == {"Authorization": "Bearer real-test-bearer-token"}
    assert recorder["url"] == "http://karoo-mcp.test:3001/mcp"
    assert recorder["initialized"] is True and recorder["listed"] is True
    assert "real-test-bearer-token" not in json.dumps(status)


def test_adapter_transport_error_is_sanitized_and_drops_cause(monkeypatch, caplog):
    import logging
    import trainair_karoo_export as module

    class FailingAsyncClient:
        def __init__(self, *, headers=None, timeout=None):
            self.headers = headers

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

    class FailingStreamContext:
        async def __aenter__(self):
            raise RuntimeError("transport blew up real-test-bearer-token Authorization: Bearer real-test-bearer-token")

        async def __aexit__(self, *_args):
            return False

    def failing_streamable(url, **kwargs):
        return FailingStreamContext()

    monkeypatch.setattr(module.httpx, "AsyncClient", FailingAsyncClient)
    monkeypatch.setattr(module, "streamable_http_client", failing_streamable)
    monkeypatch.setattr(module, "ClientSession", object)
    adapter = KarooMCPAdapter(KarooMCPConfig(url="http://karoo-mcp.test:3001/mcp", api_key="real-test-bearer-token"))
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(KarooMCPError) as error:
            adapter.auth_status()
        assert error.value.code == "KAROO_MCP_ERROR"
        assert error.value.__cause__ is None
        assert "real-test-bearer-token" not in str(error.value)
        with pytest.raises(KarooOutcomeUnknown) as create_error:
            adapter.create_workout(workout={"name": "n", "steps": []}, planned_date="2027-01-05")
        assert create_error.value.outcome_unknown is True
        assert create_error.value.__cause__ is None
        assert "real-test-bearer-token" not in str(create_error.value)
    assert "real-test-bearer-token" not in caplog.text


def test_mcp_dependency_lower_bound_exposes_streamable_http_client():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    dependencies = data["project"]["dependencies"]
    assert "mcp>=1.24,<2" in dependencies
    from mcp.client.streamable_http import streamable_http_client
    assert callable(streamable_http_client)


def test_mapping_rejects_ambiguous_links_unconfirmed_provenance_actionability_and_text_limits(harness):
    context = _schedule_and_generate(harness)
    plan, version, generation = _source_only(context)
    confirmed = _confirmed_for(context)
    workout_id = context["workout_id"]

    def call(p=plan, v=version, g=generation, placements=confirmed):
        return build_karoo_export_review(
            plan=p, version=v, generation=g, workout_id=workout_id, confirmed_placements=placements
        )

    # Multi-step exact steady mapping preserves each duration/target exactly.
    multi = deepcopy(generation)
    out = multi["engine_output"]
    workout = next(item for item in out["workouts"] if item["workout_id"] == workout_id)
    session = next(item for item in out["sessions"] if item["workout_id"] == workout_id)
    total = session["duration_minutes"] * 60
    workout["steps"] = [
        {"order": 1, "step_type": "synthetic_steady", "duration_seconds": total // 2,
         "target": {"power_ftp_fraction": 0.75}},
        {"order": 2, "step_type": "synthetic_steady", "duration_seconds": total - total // 2,
         "target": {"power_ftp_fraction": 0.91}},
    ]
    multi_review = call(g=multi)
    assert multi_review["converted_steps"] == [
        {"type": "steady", "duration_seconds": total // 2, "power": 0.75},
        {"type": "steady", "duration_seconds": total - total // 2, "power": 0.91},
    ]

    # Duplicate session/workout links are ambiguous.
    duplicate = deepcopy(generation)
    duplicate["engine_output"]["sessions"].append(deepcopy(duplicate["engine_output"]["sessions"][0]))
    with pytest.raises(KarooMappingError) as error:
        call(g=duplicate)
    assert error.value.code == "AMBIGUOUS_SESSION_WORKOUT_LINK"
    missing_session = deepcopy(generation)
    missing_session["engine_output"]["sessions"] = [
        item for item in missing_session["engine_output"]["sessions"] if item["workout_id"] != workout_id
    ]
    with pytest.raises(KarooMappingError) as error:
        call(g=missing_session)
    assert error.value.code == "AMBIGUOUS_SESSION_WORKOUT_LINK"

    # Unconfirmed placement, provenance/actionability/non-generated gates.
    with pytest.raises(KarooMappingError) as error:
        call(placements=[])
    assert error.value.code == "SESSION_NOT_CONFIRMED"
    actionable = deepcopy(generation)
    actionable["actionability_assessment"]["actionable"] = True
    with pytest.raises(KarooMappingError) as error:
        call(g=actionable)
    assert error.value.code == "DRAFT_NOT_NON_ACTIONABLE"
    blocked = deepcopy(generation)
    blocked["engine_output"]["status"] = "blocked"
    with pytest.raises(KarooMappingError) as error:
        call(g=blocked)
    assert error.value.code == "GENERATION_NOT_GENERATED"
    not_synthetic = deepcopy(generation)
    not_synthetic["engine_output"]["synthetic"] = False
    with pytest.raises(KarooMappingError) as error:
        call(g=not_synthetic)
    assert error.value.code == "DRAFT_PROVENANCE_MISSING"

    # XML/FIT text limits fail closed rather than truncate/mutate silently.
    bad_xml = deepcopy(generation)
    bad_xml_workout = next(
        item for item in bad_xml["engine_output"]["workouts"] if item["workout_id"] == workout_id
    )
    bad_xml_workout["name"] = "bad\x00name"
    with pytest.raises(KarooMappingError) as error:
        call(g=bad_xml)
    assert error.value.code == "KAROO_WORKOUT_NAME_INVALID"
    overlong_name = deepcopy(generation)
    next(
        item for item in overlong_name["engine_output"]["workouts"] if item["workout_id"] == workout_id
    )["name"] = "x" * 201
    with pytest.raises(KarooMappingError) as error:
        call(g=overlong_name)
    assert error.value.code == "KAROO_TEXT_TOO_LONG"
    overlong_ids_plan, overlong_ids_version, overlong_ids_generation = _source_only(context)
    long_plan_id = "p" * 260
    overlong_ids_plan["plan_id"] = long_plan_id
    overlong_ids_version["plan_id"] = long_plan_id
    overlong_ids_generation["plan_id"] = long_plan_id
    with pytest.raises(KarooMappingError) as error:
        call(p=overlong_ids_plan, v=overlong_ids_version, g=overlong_ids_generation)
    assert error.value.code == "KAROO_TEXT_TOO_LONG"


def test_config_validation_and_environment_loading_never_expose_secret(monkeypatch):
    monkeypatch.delenv("TRAINAIR_KAROO_MCP_URL", raising=False)
    monkeypatch.delenv("TRAINAIR_KAROO_MCP_API_KEY", raising=False)
    adapter = KarooMCPAdapter.from_env()
    assert adapter.is_configured is False
    with pytest.raises(KarooConfigurationError) as error:
        adapter.auth_status()
    assert error.value.code == "KAROO_NOT_CONFIGURED"

    monkeypatch.setenv("TRAINAIR_KAROO_MCP_URL", "http://karoo-mcp.test:3001/mcp")
    monkeypatch.setenv("TRAINAIR_KAROO_MCP_API_KEY", "secret-env-key")
    configured = KarooMCPAdapter.from_env()
    assert configured.is_configured is True
    assert "secret-env-key" not in repr(configured.config)

    monkeypatch.setenv("TRAINAIR_KAROO_MCP_URL", "http://user:pass@karoo-mcp.test:3001/mcp")
    invalid = KarooMCPAdapter.from_env()
    assert invalid.is_configured is False
    with pytest.raises(KarooConfigurationError) as error:
        invalid.auth_status()
    assert error.value.code == "KAROO_CONFIG_INVALID"
    assert "pass" not in str(error.value)

    with pytest.raises(KarooConfigurationError):
        KarooMCPConfig(url="ftp://karoo-mcp.test/mcp", api_key="key")
