"""Contract tests only: no application, engine, UI, or integration code."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from contract_relationships import assert_completion_ownership, assert_rider_owned_match, assert_same_rider


ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = [
    "rider", "onboarding-submission", "goal", "engine-input", "engine-output",
    "training-session", "structured-workout", "activity", "activity-match",
    "completion-assessment", "rider-feedback", "plan-change-proposal", "engine-rule-set",
    "planning-request", "scheduling-result", "saved-plan", "plan-version", "session-feedback",
]
SCHEMA_VERSIONS = {
    "planning-request": "0.4.0",
    "scheduling-result": "0.2.0",
    "engine-input": "0.3.0-draft",
    "saved-plan": "0.1.0",
    "plan-version": "0.1.0",
    "session-feedback": "0.1.0",
}
RIDER_A = "11111111-1111-4111-8111-111111111111"
RIDER_B = "22222222-2222-4222-8222-222222222222"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_schema(contract):
    return read_json(ROOT / f"{contract}.schema.json")


def load_examples(kind):
    return read_json(ROOT / "examples" / f"{kind}-examples.json")


@pytest.fixture(scope="session")
def registry():
    resources = [(load_schema(c)["$id"], Resource.from_contents(load_schema(c))) for c in CONTRACTS]
    return Registry().with_resources(resources)


@pytest.fixture(scope="session")
def validators(registry):
    return {
        c: Draft202012Validator(load_schema(c), registry=registry, format_checker=FormatChecker())
        for c in CONTRACTS
    }


def error_keywords(validator, instance):
    keywords = set()
    for error in validator.iter_errors(instance):
        if error.validator:
            keywords.add(error.validator)
        keywords.update(child.validator for child in error.context if child.validator)
    return keywords


@pytest.mark.parametrize("contract", CONTRACTS)
def test_schema_is_draft_2020_12_with_contract_metadata(contract):
    schema = load_schema(contract)
    Draft202012Validator.check_schema(schema)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["x-contract-version"] == SCHEMA_VERSIONS.get(contract, "0.1.0-draft")
    assert schema["$id"].endswith(f"/{contract}.schema.json")
    assert schema["x-status"] and schema["x-open-points"]


@pytest.mark.parametrize("contract", CONTRACTS)
def test_rider_id_distinguishes_confirmed_owner_boundary_from_open_details(contract):
    rider_id = load_schema(contract)["$defs"]["rider_id"]
    assert rider_id["x-status"] == "confirmed-with-open-detail"
    assert rider_id["x-open-points"] == [
        "Identifier format and generation remain proposed/open; the pattern does not select an implementation.",
        "The owner boundary is confirmed: this field references the authenticated owner, owner privacy and no anonymous access are required for the LAN milestone, and cross-rider authorization is Later. JSON Schema does not implement authentication or authorization.",
    ]


@pytest.mark.parametrize("contract", CONTRACTS)
def test_synthetic_valid_examples(contract, validators):
    examples = load_examples("valid")[contract]
    assert examples
    for example in examples:
        assert not list(validators[contract].iter_errors(example)), contract


@pytest.mark.parametrize("contract", CONTRACTS)
def test_synthetic_invalid_examples(contract, validators):
    examples = load_examples("invalid")[contract]
    assert examples
    for example in examples:
        assert not validators[contract].is_valid(example), (contract, example)


def test_invalid_examples_have_expected_violation(validators):
    expected = {
        ("rider", 0): "required",
        ("onboarding-submission", 0): "required",
        ("goal", 0): "oneOf",
        ("goal", 1): "oneOf",
        ("engine-input", 0): "additionalProperties",
        ("engine-output", 0): "required",
        ("training-session", 0): "exclusiveMinimum",
        ("structured-workout", 0): "exclusiveMinimum",
        ("activity", 0): "required",
        ("activity-match", 0): "required",
        ("completion-assessment", 0): "const",
        ("completion-assessment", 1): "required",
        ("rider-feedback", 0): "enum",
        ("plan-change-proposal", 0): "required",
        ("engine-rule-set", 0): "required",
        ("planning-request", 0): "additionalProperties",
        ("scheduling-result", 0): "maxItems",
        ("saved-plan", 0): "required",
        ("plan-version", 0): "required",
        ("session-feedback", 0): "required",
    }
    for (contract, index), keyword in expected.items():
        instance = load_examples("invalid")[contract][index]
        assert keyword in error_keywords(validators[contract], instance), (contract, keyword)


def test_four_goal_variants_and_non_event_duration(validators):
    goals = load_examples("valid")["goal"]
    assert {g["goal_type"] for g in goals} == {"event", "raise_ftp", "get_fit", "ride_farther"}
    for goal in goals:
        assert validators["goal"].is_valid(goal)
        if goal["goal_type"] == "event":
            assert "duration_weeks" not in goal
        else:
            assert goal["duration_weeks"] in (8, 12)
    unsupported = deepcopy(goals[1]); unsupported["goal_type"] = "get_faster"
    duration = deepcopy(goals[1]); duration["duration_weeks"] = 10
    assert not validators["goal"].is_valid(unsupported)
    assert not validators["goal"].is_valid(duration)
    event_with_duration = deepcopy(goals[0]); event_with_duration["duration_weeks"] = 8
    non_event_with_event = deepcopy(goals[1]); non_event_with_event["event"] = deepcopy(goals[0]["event"])
    assert not validators["goal"].is_valid(event_with_duration)
    assert not validators["goal"].is_valid(non_event_with_event)


def test_candidate_match_is_not_confirmed_without_rider_confirmation(validators):
    pending = next(m for m in load_examples("valid")["activity-match"] if m["confirmation_status"] == "pending")
    confirmed = next(m for m in load_examples("valid")["activity-match"] if m["confirmation_status"] == "confirmed")
    assert pending["confirmation_status"] == "pending"
    assert "confirmer_rider_id" not in pending and "confirmed_at" not in pending
    assert validators["activity-match"].is_valid(pending)
    assert confirmed["confirmation_status"] == "confirmed"
    assert validators["activity-match"].is_valid(confirmed)
    invalid = deepcopy(confirmed)
    del invalid["confirmer_rider_id"]; del invalid["confirmed_at"]
    assert not validators["activity-match"].is_valid(invalid)
    contradictory = deepcopy(pending); contradictory["candidate_status"] = "confirmed"
    assert not validators["activity-match"].is_valid(contradictory)


def test_match_session_eligibility_is_structured(validators):
    pending = next(m for m in load_examples("valid")["activity-match"] if m["confirmation_status"] == "pending")
    confirmed = next(m for m in load_examples("valid")["activity-match"] if m["confirmation_status"] == "confirmed")
    match = deepcopy(pending)
    match["session_reference"]["session_status"] = "completed"
    assert not validators["activity-match"].is_valid(match)
    match["session_reference"]["session_status"] = "scheduled"
    match["session_reference"]["already_matched"] = True
    assert not validators["activity-match"].is_valid(match)
    # A confirmed match may reference a later lifecycle state.
    assert validators["activity-match"].is_valid(confirmed)


def test_completion_requires_confirmed_match_and_completion_rules(validators):
    assessment = load_examples("valid")["completion-assessment"][0]
    assert validators["completion-assessment"].is_valid(assessment)
    missing_rules = deepcopy(assessment); del missing_rules["completion_rules"]
    assert not validators["completion-assessment"].is_valid(missing_rules)
    pending_match = deepcopy(assessment)
    pending_match["confirmed_match"]["candidate_status"] = "pending_review"
    pending_match["confirmed_match"]["confirmation_status"] = "pending"
    pending_match["confirmed_match"]["session_reference"]["session_status"] = "scheduled"
    pending_match["confirmed_match"]["session_reference"]["already_matched"] = False
    del pending_match["confirmed_match"]["confirmer_rider_id"]
    del pending_match["confirmed_match"]["confirmed_at"]
    assert validators["activity-match"].is_valid(pending_match["confirmed_match"])
    assert not validators["completion-assessment"].is_valid(pending_match)


def test_pending_plan_change_has_no_approved_effect(validators):
    pending = next(p for p in load_examples("valid")["plan-change-proposal"] if p["proposal_status"] == "pending")
    confirmed = next(p for p in load_examples("valid")["plan-change-proposal"] if p["proposal_status"] == "confirmed")
    rejected = next(p for p in load_examples("valid")["plan-change-proposal"] if p["proposal_status"] == "rejected")
    assert pending["proposal_status"] == "pending"
    assert "confirmed_at" not in pending and "rejected_at" not in pending
    assert "approved_plan_version" not in pending
    assert validators["plan-change-proposal"].is_valid(pending)
    assert validators["plan-change-proposal"].is_valid(confirmed)
    assert validators["plan-change-proposal"].is_valid(rejected)
    confirmed["confirmed_at"] = None
    assert not validators["plan-change-proposal"].is_valid(confirmed)
    confirmed = next(p for p in load_examples("valid")["plan-change-proposal"] if p["proposal_status"] == "confirmed")
    del confirmed["confirmer_rider_id"]
    assert not validators["plan-change-proposal"].is_valid(confirmed)
    rejected_missing = next(p for p in load_examples("valid")["plan-change-proposal"] if p["proposal_status"] == "rejected")
    del rejected_missing["rejected_at"]
    assert not validators["plan-change-proposal"].is_valid(rejected_missing)
    confirmed_with_rejection = next(p for p in load_examples("valid")["plan-change-proposal"] if p["proposal_status"] == "confirmed")
    confirmed_with_rejection["rejected_at"] = "2026-12-26T11:21:00Z"
    assert not validators["plan-change-proposal"].is_valid(confirmed_with_rejection)
    rejected_with_confirmation = next(p for p in load_examples("valid")["plan-change-proposal"] if p["proposal_status"] == "rejected")
    rejected_with_confirmation["confirmed_at"] = "2026-12-26T11:20:00Z"
    rejected_with_confirmation["confirmer_rider_id"] = rejected_with_confirmation["rider_id"]
    assert not validators["plan-change-proposal"].is_valid(rejected_with_confirmation)
    attempted_direct_effect = deepcopy(pending); attempted_direct_effect["approved_plan_version"] = "1"
    assert not validators["plan-change-proposal"].is_valid(attempted_direct_effect)


def test_every_contract_has_an_ownership_reference():
    for contract in CONTRACTS:
        schema = load_schema(contract)
        assert "rider_id" in schema["properties"], contract
        if contract != "engine-rule-set":
            assert "rider_id" in schema["required"], contract


def test_executable_test_only_rider_ownership_boundaries():
    rider = load_examples("valid")["rider"][0]
    activity = load_examples("valid")["activity"][0]
    match = load_examples("valid")["activity-match"][1]
    assessment = load_examples("valid")["completion-assessment"][0]
    assert_same_rider(rider, activity, match, assessment)
    assert_rider_owned_match(match)
    assert_completion_ownership(assessment)

    other_activity = deepcopy(activity); other_activity["rider_id"] = RIDER_B
    with pytest.raises(AssertionError):
        assert_same_rider(match, other_activity)
    other_confirmer = deepcopy(match); other_confirmer["confirmer_rider_id"] = RIDER_B
    with pytest.raises(AssertionError):
        assert_rider_owned_match(other_confirmer)
    other_session = deepcopy(assessment); other_session["confirmed_match"]["session_reference"]["session_id"] = RIDER_B
    with pytest.raises(AssertionError):
        assert_completion_ownership(other_session)


def test_engine_contract_rejects_nested_ui_and_karoo_fields(validators):
    for contract in ("engine-input", "engine-output"):
        instance = deepcopy(load_examples("valid")[contract][0])
        instance["recent_riding" if contract == "engine-input" else "karoo_export"] = {"ui_theme": "dark"}
        assert not validators[contract].is_valid(instance)
    output_schema = load_schema("engine-output")
    assert output_schema["x-determinism"]["requirement"] == "Identical engine input and rule-set version produce identical engine output."
    assert output_schema["x-determinism"]["implementation"] == "Implemented by the deterministic engine foundation PR; synthetic fixtures only."


def test_feedback_variants_and_activity_sources_are_covered(validators):
    feedback = load_examples("valid")["rider-feedback"]
    assert {f["report_type"] for f in feedback} == {"rpe", "pain", "illness", "reschedule"}
    assert all(validators["rider-feedback"].is_valid(f) for f in feedback)
    invalid = deepcopy(feedback[0]); invalid["report_type"] = "soreness"
    assert not validators["rider-feedback"].is_valid(invalid)
    activities = load_examples("valid")["activity"]
    assert {a["source"]["type"] for a in activities} == {"strava", "head_unit", "fit_upload", "manual"}
    assert all(validators["activity"].is_valid(a) for a in activities)


def test_strava_sync_request_envelope_is_explicit(validators):
    activity = deepcopy(load_examples("valid")["activity"][0])
    activity["sync_request"] = {
        "sync_request_id": "abcdefab-cdef-4abc-8def-abcdefabcdef",
        "trigger": "app_open", "source": "strava",
        "requested_window": {"lookback_days": 14}, "status": "attempted",
        "requested_at": "2026-12-26T10:15:00Z",
    }
    assert validators["activity"].is_valid(activity)
    activity["sync_request"]["requested_window"]["lookback_days"] = 7
    assert not validators["activity"].is_valid(activity)


def test_cross_fixture_rule_set_references_are_coherent():
    examples = load_examples("valid")
    rule = examples["engine-rule-set"][0]
    expected = {"rule_set_id": rule["rule_set_id"], "version": rule["version"], "content_hash": rule["content_hash"]}
    assert examples["engine-input"][0]["rule_set_reference"] == expected
    assert examples["engine-output"][0]["rule_set_reference"] == expected


def test_rule_set_ownership_and_null_convention(validators):
    rules = load_examples("valid")["engine-rule-set"]
    rider_owned = next(r for r in rules if r["ownership_type"] == "rider")
    shared = next(r for r in rules if r["ownership_type"] == "shared")
    assert validators["engine-rule-set"].is_valid(rider_owned)
    assert validators["engine-rule-set"].is_valid(shared)
    shared_with_rider = deepcopy(shared); shared_with_rider["rider_id"] = RIDER_A
    assert not validators["engine-rule-set"].is_valid(shared_with_rider)
    rider_without_owner = deepcopy(rider_owned); del rider_without_owner["rider_id"]
    assert not validators["engine-rule-set"].is_valid(rider_without_owner)
    null_rules = deepcopy(rider_owned); null_rules["rules"]["scheduling"] = {"structured_experience": None}
    assert not validators["engine-rule-set"].is_valid(null_rules)
    null_onboarding = deepcopy(load_examples("valid")["onboarding-submission"][0]); null_onboarding["imported_values"]["structured_experience"] = None
    assert not validators["onboarding-submission"].is_valid(null_onboarding)


def test_feedback_payloads_cannot_use_other_variant_fields(validators):
    reports = load_examples("valid")["rider-feedback"]
    pain = next(r for r in reports if r["report_type"] == "pain")
    illness = next(r for r in reports if r["report_type"] == "illness")
    pain_with_rpe = deepcopy(pain); pain_with_rpe["report"] = {"rpe": 7}
    illness_with_reschedule = deepcopy(illness); illness_with_reschedule["report"] = {"requested_date": "2026-12-28"}
    assert not validators["rider-feedback"].is_valid(pain_with_rpe)
    assert not validators["rider-feedback"].is_valid(illness_with_reschedule)


def test_rider_profile_open_fields_resolve_and_reject_null(validators):
    rider = deepcopy(load_examples("valid")["rider"][0])
    rider["profile_metadata"]["synthetic_extra"] = {"label": "synthetic", "values": [1, True]}
    assert validators["rider"].is_valid(rider)

    rider["profile_metadata"]["synthetic_extra"] = {"label": None}
    errors = list(validators["rider"].iter_errors(rider))
    paths = []
    def collect_paths(items):
        for error in items:
            paths.append(tuple(error.absolute_path))
            collect_paths(error.context)
    collect_paths(errors)
    assert ("profile_metadata", "synthetic_extra", "label") in paths


def test_timestamp_format_is_enforced(validators):
    rider = deepcopy(load_examples("valid")["rider"][0])
    rider["created_at"] = "not-a-timestampZ"
    assert not validators["rider"].is_valid(rider)
    rider["created_at"] = "2026-99-99T99:99:99Z"
    assert not validators["rider"].is_valid(rider)


def test_ftp_provenance_is_required_only_with_ftp_watts(validators):
    example = deepcopy(load_examples("valid")["engine-input"][0])
    assert validators["engine-input"].is_valid(example)
    for field in ("ftp_source", "ftp_method", "ftp_date"):
        invalid = deepcopy(example)
        del invalid["fitness_metrics"][field]
        assert not validators["engine-input"].is_valid(invalid), field
    without_ftp = deepcopy(example)
    without_ftp["fitness_metrics"] = {"heart_rate_bpm": 130}
    assert validators["engine-input"].is_valid(without_ftp)
    critical_power = deepcopy(example)
    critical_power["fitness_metrics"] = {"critical_power_watts": 260}
    assert not validators["engine-input"].is_valid(critical_power)
    empty_source = deepcopy(example)
    empty_source["fitness_metrics"]["ftp_source"] = ""
    assert not validators["engine-input"].is_valid(empty_source)
    empty_method = deepcopy(example)
    empty_method["fitness_metrics"]["ftp_method"] = ""
    assert not validators["engine-input"].is_valid(empty_method)


def test_engine_output_requires_input_hash_even_with_input_reference(validators):
    generated = deepcopy(load_examples("valid")["engine-output"][0])
    generated["input_reference"] = {"engine_input_id": "55555555-5555-4555-8555-555555555555"}
    assert validators["engine-output"].is_valid(generated)
    reference_only = deepcopy(generated)
    del reference_only["input_hash"]
    assert not validators["engine-output"].is_valid(reference_only)


def test_engine_input_resolved_slots_and_planning_reference_contract(validators):
    schema = load_schema("engine-input")
    assert schema["x-contract-version"] == "0.3.0-draft"
    examples = load_examples("valid")["engine-input"]
    legacy = next(example for example in examples if "resolved_slots" not in example)
    assert validators["engine-input"].is_valid(legacy)
    resolved = next(example for example in examples if "resolved_slots" in example)
    assert validators["engine-input"].is_valid(resolved)
    assert set(schema["properties"]) >= {"resolved_slots", "planning_reference"}

    missing_reference = deepcopy(resolved)
    del missing_reference["planning_reference"]
    assert not validators["engine-input"].is_valid(missing_reference)
    missing_slots = deepcopy(resolved)
    del missing_slots["resolved_slots"]
    assert not validators["engine-input"].is_valid(missing_slots)
    both_ids = deepcopy(resolved)
    both_ids["resolved_slots"][0]["slot_id"] = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
    assert not validators["engine-input"].is_valid(both_ids)
    neither_id = deepcopy(resolved)
    del neither_id["resolved_slots"][0]["alternative_id"]
    assert not validators["engine-input"].is_valid(neither_id)
    for field in ("session_key", "week", "family", "template_index", "scheduled_date", "duration_minutes", "duration_source", "environment"):
        missing = deepcopy(resolved)
        del missing["resolved_slots"][0][field]
        assert not validators["engine-input"].is_valid(missing), field
    bad_environment = deepcopy(resolved)
    bad_environment["resolved_slots"][0]["environment"] = "underwater"
    assert not validators["engine-input"].is_valid(bad_environment)
    bad_duration = deepcopy(resolved)
    bad_duration["resolved_slots"][0]["duration_minutes"] = 0
    assert not validators["engine-input"].is_valid(bad_duration)
    bad_reference = deepcopy(resolved)
    bad_reference["planning_reference"]["scheduling_input_hash"] = "not-a-hash"
    assert not validators["engine-input"].is_valid(bad_reference)

    session = deepcopy(load_examples("valid")["training-session"][0])
    session.update({
        "session_key": "synthetic-session-1",
        "session_family": "endurance",
        "environment": "indoor",
        "template_reference": {"week": 1, "family": "endurance", "variant": "sweet_spot", "template_index": 0},
    })
    assert validators["training-session"].is_valid(session)
    session["environment"] = "underwater"
    assert not validators["training-session"].is_valid(session)


def test_engine_input_recent_riding_structured_experience_and_removed_fields(validators):
    schema = load_schema("engine-input")
    recent = schema["properties"]["recent_riding"]
    assert set(recent["properties"]) == {
        "rides_per_week", "longest_ride_meters", "structured_experience"
    }
    assert recent["required"] == ["structured_experience"]
    assert recent["properties"]["structured_experience"]["enum"] == [
        "New to structured training",
        "Some structured rides",
        "Experienced with structured training",
    ]
    example = deepcopy(load_examples("valid")["engine-input"][0])
    assert validators["engine-input"].is_valid(example)
    missing = deepcopy(example)
    del missing["recent_riding"]["structured_experience"]
    assert not validators["engine-input"].is_valid(missing)
    unknown = deepcopy(example)
    unknown["recent_riding"]["structured_experience"] = "Expert"
    assert not validators["engine-input"].is_valid(unknown)
    for removed in ("weekly_hours", "recent_break", "other_training"):
        legacy = deepcopy(example)
        legacy["recent_riding"][removed] = "legacy"
        assert not validators["engine-input"].is_valid(legacy)


def test_planning_request_structured_experience_enum_and_available_day_semantics(validators):
    example = deepcopy(load_examples("valid")["planning-request"][0])
    assert validators["planning-request"].is_valid(example)
    for experience in (
        "New to structured training",
        "Some structured rides",
        "Experienced with structured training",
    ):
        candidate = deepcopy(example)
        candidate["structured_experience"] = experience
        assert validators["planning-request"].is_valid(candidate)
    invalid = deepcopy(example)
    invalid["structured_experience"] = "Expert"
    assert not validators["planning-request"].is_valid(invalid)
    old = deepcopy(example)
    old["contract_version"] = "0.3.0"
    old["time_zone"] = {"iana_id": "Europe/Amsterdam", "rider_confirmed": True}
    assert not validators["planning-request"].is_valid(old)
    legacy_timezone = deepcopy(example)
    legacy_timezone["time_zone"] = {"iana_id": "Europe/Amsterdam", "rider_confirmed": True}
    assert not validators["planning-request"].is_valid(legacy_timezone)
    unavailable = deepcopy(example)
    unavailable["soft_preferences"]["weekday_targets"]["tue"] = 0
    assert validators["planning-request"].is_valid(unavailable)


def test_rule_set_open_points_may_be_empty_unless_draft_unresolved(validators):
    resolved = deepcopy(load_examples("valid")["engine-rule-set"][0])
    resolved["open_points"] = []
    assert validators["engine-rule-set"].is_valid(resolved)
    unresolved = deepcopy(resolved)
    unresolved["validation_status"] = "draft_unresolved"
    assert not validators["engine-rule-set"].is_valid(unresolved)
    unresolved["open_points"] = ["Synthetic unresolved rule must block generation."]
    assert validators["engine-rule-set"].is_valid(unresolved)


def test_planning_request_contract_fixed_defaults_and_state():
    schema = load_schema("planning-request")
    assert schema["$id"] == "https://schema.trainair.local/planning-request.schema.json"
    assert schema["x-contract-version"] == "0.4.0"
    assert schema["x-status"] == "confirmed-with-open-detail"
    assert schema["properties"]["contract_version"]["const"] == "0.4.0"
    assert "time_zone" not in schema["properties"]
    assert "time_zone" not in schema["required"]
    assert schema["properties"]["structured_experience"]["enum"] == [
        "New to structured training",
        "Some structured rides",
        "Experienced with structured training",
    ]
    assert "structured_experience" in schema["required"]
    weekday = schema["properties"]["soft_preferences"]["properties"]["weekday_targets"]
    assert set(weekday["required"]) == {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}
    assert weekday["additionalProperties"] is False
    assert "0 means the day is unavailable" in weekday["description"]
    assert schema["additionalProperties"] is False
    assert "availability_notes" not in schema["properties"]


def test_scheduling_result_conditional_schema_invariants():
    schema = load_schema("scheduling-result")
    assert schema["$id"] == "https://schema.trainair.local/scheduling-result.schema.json"
    assert schema["x-contract-version"] == "0.2.0"
    assert schema["properties"]["result_version"]["const"] == "0.2.0"
    assert "time_zone_iana" not in schema["properties"]
    assert "time_zone_iana" not in schema["required"]
    validator = Draft202012Validator(
        schema,
        registry=Registry().with_resources([
            (schema["$id"], Resource.from_contents(schema))
        ]),
        format_checker=FormatChecker(),
    )
    examples = load_examples("valid")["scheduling-result"]
    pending, ready = deepcopy(examples[0]), deepcopy(examples[1])
    assert validator.is_valid(pending)
    assert validator.is_valid(ready)
    legacy_timezone = deepcopy(pending)
    legacy_timezone["time_zone_iana"] = "Europe/Amsterdam"
    assert not validator.is_valid(legacy_timezone)

    blocked_with_slots = deepcopy(ready)
    blocked_with_slots["status"] = "blocked"
    blocked_with_slots["conflicts"] = [{
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "kind": "resolved_slot_engine_contract_unavailable",
        "blocks_scheduling": True,
        "rider_action": "resolve_blocking_condition",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "RESOLVED_SLOT_ENGINE_INPUT_CONTRACT_NOT_APPROVED",
        "message": "Synthetic invalid example.",
    }]
    assert not validator.is_valid(blocked_with_slots)

    synthetic_ready = deepcopy(ready)
    synthetic_ready["synthetic"] = True
    synthetic_ready["test_only"] = True
    assert not validator.is_valid(synthetic_ready)

    test_only_slot = deepcopy(ready)
    test_only_slot["planned_slots"][0]["duration_source"]["approval_status"] = "test-only"
    test_only_slot["planned_slots"][0]["duration_source"]["duration_rule_status"] = "test-only"
    assert not validator.is_valid(test_only_slot)

    pending_with_slots = deepcopy(pending)
    pending_with_slots["planned_slots"] = [deepcopy(ready["planned_slots"][0])]
    assert not validator.is_valid(pending_with_slots)

    terminal_confirmed = deepcopy(pending)
    terminal_confirmed["status"] = "blocked"
    terminal_confirmed["conflicts"] = [{
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "kind": "resolved_slot_engine_contract_unavailable",
        "blocks_scheduling": True,
        "rider_action": "resolve_blocking_condition",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "RESOLVED_SLOT_ENGINE_INPUT_CONTRACT_NOT_APPROVED",
        "message": "Synthetic engine gate with preserved confirmed placement context.",
    }, *terminal_confirmed["conflicts"]]
    conflict_by_id = {
        item["conflict_id"]: item for item in terminal_confirmed["conflicts"]
    }
    alternatives_by_session = {}
    for alternative in terminal_confirmed["placement_alternatives"]:
        alternatives_by_session.setdefault(alternative["session_key"], []).append(alternative)
    updated_confirmations = []
    for item in terminal_confirmed["confirmations"]:
        conflict = conflict_by_id[item["conflict_id"]]
        confirmation = {
            **item,
            "status": "confirmed",
            "explicit_rider_confirmation": True,
            "confirmed_at": "2027-01-02T10:00:00Z",
        }
        if conflict.get("requires_alternative_selection"):
            confirmation["selected_alternative_id"] = alternatives_by_session[
                conflict["planned_session_key"]
            ][0]["alternative_id"]
        updated_confirmations.append(confirmation)
    terminal_confirmed["confirmations"] = updated_confirmations
    assert validator.is_valid(terminal_confirmed)
    no_engine_gate = deepcopy(terminal_confirmed)
    no_engine_gate["conflicts"] = [
        item for item in no_engine_gate["conflicts"]
        if item["kind"] != "resolved_slot_engine_contract_unavailable"
    ]
    assert not validator.is_valid(no_engine_gate)
    mixed_blocking = deepcopy(terminal_confirmed)
    mixed_blocking["conflicts"].append({
        "conflict_id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
        "kind": "hard_constraint",
        "blocks_scheduling": True,
        "rider_action": "adjust_schedule",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "SYNTHETIC_HARD_BLOCK",
        "message": "Synthetic mixed blocking conflict.",
    })
    assert not validator.is_valid(mixed_blocking)

    non_blocking_hard = deepcopy(pending)
    non_blocking_hard["conflicts"] = [{
        "conflict_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "kind": "hard_constraint",
        "blocks_scheduling": False,
        "rider_action": "adjust_schedule",
        "requires_explicit_rider_confirmation": False,
        "requires_alternative_selection": False,
        "reason_code": "SYNTHETIC",
        "message": "Hard conflict must block.",
    }]
    assert not validator.is_valid(non_blocking_hard)

    unconfirmed_ready = deepcopy(ready)
    unconfirmed_ready["confirmations"] = [{
        "confirmation_id": "99999999-9999-4999-8999-999999999999",
        "conflict_id": pending["conflicts"][0]["conflict_id"],
        "status": "pending",
        "explicit_rider_confirmation": False,
    }]
    assert not validator.is_valid(unconfirmed_ready)

    pending_with_timestamp = deepcopy(pending)
    pending_with_timestamp["confirmations"][0]["confirmed_at"] = "2026-12-28T10:00:00Z"
    assert not validator.is_valid(pending_with_timestamp)


def test_engine_output_status_cannot_bypass_result_shape(validators):
    generated = deepcopy(load_examples("valid")["engine-output"][0])
    blocked = deepcopy(load_examples("valid")["engine-output"][-1])
    assert validators["engine-output"].is_valid(generated)
    assert validators["engine-output"].is_valid(blocked)

    missing_status = deepcopy(generated)
    del missing_status["status"]
    assert not validators["engine-output"].is_valid(missing_status)
    unknown_status = deepcopy(generated)
    unknown_status["status"] = "unknown"
    assert not validators["engine-output"].is_valid(unknown_status)

    for field in ("plan_id", "plan_version"):
        generated_without_identity = deepcopy(generated)
        del generated_without_identity[field]
        assert not validators["engine-output"].is_valid(generated_without_identity), field
    for field in ("plan_id", "plan_version", "sessions", "workouts"):
        blocked_with_field = deepcopy(blocked)
        blocked_with_field[field] = [] if field in {"sessions", "workouts"} else "77777777-7777-4777-8777-777777777777"
        assert not validators["engine-output"].is_valid(blocked_with_field), field
