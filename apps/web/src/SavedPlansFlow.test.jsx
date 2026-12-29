import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { OnboardingFlow } from './OnboardingFlow';
import { identityKey } from './PlanCalendar';

const RIDER_ID = '11111111-1111-4111-8111-111111111111';
const RULE_REFERENCE = {
  rule_set_id: 'ffffffff-ffff-4fff-8fff-ffffffffffff',
  rule_set_version: '0.2.0-test',
  content_hash: 'sha256:' + 'b'.repeat(64),
  approval_status: 'test-only',
};
const TIMESTAMPS = {
  created: '2027-01-02T10:00:00.000Z',
  updated: '2027-01-02T10:05:00.000Z',
};

function alt(id, sessionKey, date, weekday) {
  return {
    alternative_id: id,
    session_key: sessionKey,
    week: 1,
    scheduled_date: date,
    weekday,
    duration_minutes: 45,
    duration_source: {
      rule_set_id: RULE_REFERENCE.rule_set_id,
      rule_set_version: RULE_REFERENCE.rule_set_version,
      content_hash: RULE_REFERENCE.content_hash,
      approval_status: 'test-only',
      duration_rule: 'session_duration_minutes',
      duration_rule_status: 'test-only',
    },
    environment: 'outdoor',
    requires_explicit_rider_confirmation: false,
  };
}

function initialResult() {
  const sessionA = 'session-a';
  const sessionB = 'session-b';
  return {
    result_version: '0.2.0',
    result_id: 'result-1',
    request_id: '66666666-6666-4666-8666-666666666666',
    rider_id: RIDER_ID,
    source_submission_id: 'api-submission-1',
    plan_start_date: '2027-01-04',
    input_hash: 'sha256:' + 'a'.repeat(64),
    synthetic: true,
    test_only: true,
    status: 'confirmation_required',
    rule_set_reference: RULE_REFERENCE,
    conflicts: [
      {
        conflict_id: 'conflict-select-a',
        kind: 'soft_conflict',
        blocks_scheduling: false,
        rider_action: 'select_alternative',
        requires_explicit_rider_confirmation: true,
        requires_alternative_selection: true,
        reason_code: 'MULTIPLE_SOFT_PLACEMENT_ALTERNATIVES',
        message: 'Multiple soft placement alternatives exist; rider must select one without silent ranking.',
        planned_session_key: sessionA,
      },
      {
        conflict_id: 'conflict-select-b',
        kind: 'soft_conflict',
        blocks_scheduling: false,
        rider_action: 'select_alternative',
        requires_explicit_rider_confirmation: true,
        requires_alternative_selection: true,
        reason_code: 'MULTIPLE_SOFT_PLACEMENT_ALTERNATIVES',
        message: 'Multiple soft placement alternatives exist; rider must select one without silent ranking.',
        planned_session_key: sessionB,
      },
    ],
    confirmations: [
      { confirmation_id: 'confirmation-a', conflict_id: 'conflict-select-a', status: 'pending', explicit_rider_confirmation: false },
      { confirmation_id: 'confirmation-b', conflict_id: 'conflict-select-b', status: 'pending', explicit_rider_confirmation: false },
    ],
    placement_alternatives: [
      alt('alt-a-mon', sessionA, '2027-01-04', 'mon'),
      alt('alt-a-tue', sessionA, '2027-01-05', 'tue'),
      alt('alt-b-wed', sessionB, '2027-01-06', 'wed'),
      alt('alt-b-thu', sessionB, '2027-01-07', 'thu'),
    ],
    planned_slots: [],
  };
}

function onboardingSubmission() {
  return {
    rider_id: RIDER_ID,
    submission_id: 'api-submission-1',
    import_sources: [{ source: 'synthetic_demo_import', imported_at: '2026-12-26T10:05:00Z' }],
    imported_values: {
      display_name: 'Sam Example',
      email: 'sam.example@example.test',
      goal_type: 'raise_ftp',
      duration_weeks: 8,
      rides_per_week: 3,
      longest_ride_kilometers: 60,
      structured_experience: 'Some structured rides',
      sensors: ['power'],
      indoor_setup: true,
      ftp_watts: 250,
      ftp_source: 'Synthetic field test',
      ftp_method: '20-minute test',
      ftp_date: '2026-12-20',
      heart_rate_bpm: 165,
      weight_kilograms: 75,
      terrain: 'Road',
      availability_minutes: { mon: 60, tue: 0, wed: 60, thu: 0, fri: 0, sat: 120, sun: 60 },
      long_ride_day: 'sat',
      max_sessions_per_week: 4,
      preference: 'outdoor',
    },
    rider_corrections: { adult_confirmed: true },
    submission_status: 'confirmed',
    confirmed_at: '2027-01-02T10:00:00.000Z',
  };
}

function planningRequest(submissionId = 'api-submission-1', overrides = {}) {
  return {
    contract_version: '0.4.0',
    request_id: 'request-1',
    rider_id: RIDER_ID,
    source_submission_id: submissionId,
    confirmed_at: '2027-01-02T10:00:00.000Z',
    confirmed_by_rider: true,
    plan_start_date: '2027-01-04',
    structured_experience: 'Some structured rides',
    hard_constraints: {
      blocked_dates: [],
      long_ride_day: 'sat',
      max_sessions_per_week: 4,
      equipment_capabilities: { indoor_setup: true },
    },
    soft_preferences: {
      weekday_targets: { mon: 60, tue: 0, wed: 60, thu: 0, fri: 0, sat: 120, sun: 60 },
      indoor_outdoor_preference: 'outdoor',
    },
    ...overrides,
  };
}

function makeVersion({
  versionNumber = 1,
  result = initialResult(),
  decisions = { confirmations: [] },
  request = planningRequest(),
  submission = onboardingSubmission(),
  changeReason = 'Initial plan',
  source = 'initial',
  created = TIMESTAMPS.created,
} = {}) {
  return {
    contract_version: '0.1.0',
    version_id: `version-${versionNumber}`,
    plan_id: 'plan-1',
    rider_id: RIDER_ID,
    version_number: versionNumber,
    created_at: created,
    change_reason: changeReason,
    source,
    onboarding_submission: submission,
    planning_request: request,
    scheduling_result: result,
    rider_decisions: decisions,
    rule_set_reference: RULE_REFERENCE,
    assessment_placeholders: [
      { timing: 'start', week: 1 },
      { timing: 'week_8', week: 8 },
    ],
  };
}

function makePlan(version, overrides = {}) {
  const versions = overrides.versions || [{
    version_number: version.version_number,
    version_id: version.version_id,
    created_at: version.created_at,
    change_reason: version.change_reason,
    source: version.source,
  }];
  return {
    contract_version: '0.1.0',
    plan_id: 'plan-1',
    rider_id: RIDER_ID,
    created_at: TIMESTAMPS.created,
    updated_at: TIMESTAMPS.updated,
    current_version_number: version.version_number,
    current_version_id: version.version_id,
    status: version.scheduling_result.status,
    revision: overrides.revision || version.version_number,
    rule_set_reference: RULE_REFERENCE,
    versions,
    ...overrides,
  };
}

function response(status, payload) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  };
}

function mockHash(text) {
  let value = 0x811c9dc5;
  for (let index = 0; index < text.length; index += 1) {
    value ^= text.charCodeAt(index);
    value = Math.imul(value, 0x01000193) >>> 0;
  }
  return `sha256:${value.toString(16).padStart(8, '0').repeat(8)}`;
}

function resultWithDecision(result, decisions) {
  const selectedByConflict = new Map(decisions.confirmations.map((item) => [item.conflict_id, item]));
  const confirmations = result.confirmations.map((confirmation) => {
    const decision = selectedByConflict.get(confirmation.conflict_id);
    if (!decision) return confirmation;
    return {
      ...confirmation,
      status: decision.status,
      explicit_rider_confirmation: decision.explicit_rider_confirmation,
      ...(decision.status === 'confirmed' ? { confirmed_at: decision.confirmed_at } : {}),
      ...(decision.selected_alternative_id ? { selected_alternative_id: decision.selected_alternative_id } : {}),
    };
  });
  const allConfirmed = confirmations.length > 0 && confirmations.every((item) => item.status === 'confirmed');
  const conflicts = allConfirmed
    ? [{
      conflict_id: 'conflict-engine-gate',
      kind: 'resolved_slot_engine_contract_unavailable',
      blocks_scheduling: true,
      rider_action: 'resolve_blocking_condition',
      requires_explicit_rider_confirmation: false,
      requires_alternative_selection: false,
      reason_code: 'RESOLVED_SLOT_ENGINE_INPUT_CONTRACT_NOT_APPROVED',
      message: 'Scheduling mechanics are synthetic/test-only and ready_for_engine is unreachable in runtime.',
    }, ...result.conflicts]
    : result.conflicts;
  return {
    ...result,
    result_id: `result-after-${decisions.confirmations.length}`,
    input_hash: mockHash(JSON.stringify(decisions.confirmations.map((item) => [
      item.conflict_id, item.status, item.selected_alternative_id || null,
    ]))),
    status: allConfirmed ? 'blocked' : 'confirmation_required',
    conflicts,
    confirmations,
    placement_alternatives: result.placement_alternatives,
  };
}

function createMockApi({
  initialStatus = 'confirmation_required',
  submissionSeed = 0,
  feedbackFailures = 0,
  feedbackConflicts = 0,
  generationFailures = 0,
  generationConflicts = 0,
} = {}) {
  const state = {
    currentVersion: makeVersion({ result: { ...initialResult(), status: initialStatus } }),
    currentPlan: null,
    plans: [],
    submissions: [],
    requests: [],
    versionSnapshots: {},
    currentFeedback: [],
    versionFeedback: { 1: [], 2: [] },
    feedbackCounter: 0,
    failFeedback: feedbackFailures,
    feedbackConflicts,
    versionGenerations: { 1: [], 2: [] },
    generationCounter: 0,
    karooExports: [],
    failGeneration: generationFailures,
    generationConflicts,
  };
  state.currentPlan = makePlan(state.currentVersion);
  state.plans = [state.currentPlan];
  state.versionSnapshots[1] = structuredClone(state.currentVersion);
  let submissionCounter = submissionSeed;

  function latestGenerationFor(version, plan, { record } = {}) {
    const versionGenerations = state.versionGenerations[version.version_number] || [];
    const raw = record || versionGenerations[versionGenerations.length - 1];
    if (!raw) return null;
    return {
      ...raw,
      draft: true,
      stale: raw.scheduling_input_hash !== version.scheduling_result.input_hash,
      read_only: raw.version_id !== plan.current_version_id,
    };
  }

  function buildMockGeneration() {
    const result = state.currentVersion.scheduling_result;
    const alternatives = result.placement_alternatives || [];
    const confirmed = (result.confirmations || [])
      .filter((confirmation) => confirmation.status === 'confirmed' && confirmation.selected_alternative_id)
      .map((confirmation) => alternatives.find(
        (item) => item.alternative_id === confirmation.selected_alternative_id,
      ))
      .filter(Boolean);
    const resolvedSlots = confirmed.map((alternative, index) => ({
      session_key: alternative.session_key,
      alternative_id: alternative.alternative_id,
      week: alternative.week,
      family: index === 0 ? 'endurance' : 'threshold_development',
      template_index: index,
      scheduled_date: alternative.scheduled_date,
      duration_minutes: alternative.duration_minutes,
      duration_source: alternative.duration_source,
      environment: alternative.environment,
    }));
    const sessions = resolvedSlots.map((slot) => ({
      rider_id: RIDER_ID,
      session_id: `generated-session-${slot.session_key}`,
      workout_id: `generated-workout-${slot.session_key}`,
      session_key: slot.session_key,
      scheduled_date: slot.scheduled_date,
      duration_minutes: slot.duration_minutes,
      environment: slot.environment,
      purpose: `Endurance draft ${slot.session_key}`,
      session_intent: 'endurance',
      session_family: slot.family,
      target_power_range: { low: 0.56, high: 0.75 },
      intensity: { power_ftp_fraction: 0.655 },
      zone: 'zone_2',
      zone_label: 'Zone 2 · Endurance',
      synthetic: true,
      test_only: true,
    }));
    const workouts = sessions.map((session) => ({
      rider_id: RIDER_ID,
      workout_id: session.workout_id,
      canonical_version: '0.1.0-test',
      name: `Synthetic draft ${session.session_key}`,
      steps: [{
        order: 1,
        step_type: 'synthetic_steady',
        duration_seconds: session.duration_minutes * 60,
        target: { power_ftp_fraction: 0.655 },
      }],
      synthetic: true,
      test_only: true,
    }));
    state.generationCounter += 1;
    return {
      generation_id: `generation-${state.generationCounter}`,
      plan_id: state.currentPlan.plan_id,
      version_id: state.currentVersion.version_id,
      version_number: state.currentVersion.version_number,
      rider_id: RIDER_ID,
      engine_input: {
        planning_reference: {
          plan_id: state.currentPlan.plan_id,
          plan_version_id: state.currentVersion.version_id,
          plan_version_number: state.currentVersion.version_number,
          scheduling_result_id: result.result_id,
          scheduling_input_hash: result.input_hash,
        },
        resolved_slots: resolvedSlots,
      },
      engine_output: {
        status: 'generated',
        synthetic: true,
        test_only: true,
        sessions,
        workouts,
        diagnostics: [],
      },
      input_hash: mockHash(JSON.stringify(resolvedSlots)),
      scheduling_input_hash: result.input_hash,
      actionability_assessment: {
        actionable: false,
        blockers: ['SYNTHETIC_TEST_FIXTURE'],
        diagnostic_classifications: [],
      },
      created_at: '2027-01-02T10:50:00.000Z',
    };
  }

  const fetchMock = vi.fn(async (url, options = {}) => {
    const method = options.method || 'GET';
    const body = options.body ? JSON.parse(options.body) : {};
    if (url === '/api/onboarding' && method === 'POST') {
      submissionCounter += 1;
      const saved = {
        submission_id: `api-submission-${submissionCounter}`,
        rider_id: body.rider_id,
        confirmed_at: '2027-01-02T10:00:00.000Z',
        submission_status: 'confirmed',
      };
      state.submissions.push({ saved, body });
      return response(200, saved);
    }
    if (url === '/api/schedule' && method === 'POST') {
      state.requests.push({ url, body });
      if (!body.plan_id) {
        return response(200, {
          scheduling_result: state.currentVersion.scheduling_result,
          assessment_placeholders: state.currentVersion.assessment_placeholders,
          plan: state.currentPlan,
          current_version: state.currentVersion,
          plan_id: state.currentPlan.plan_id,
          version_number: 1,
          version_id: state.currentVersion.version_id,
          revision: state.currentPlan.revision,
          session_feedback: state.currentFeedback,
          latest_generation: latestGenerationFor(state.currentVersion, state.currentPlan),
        });
      }
      const newVersion = makeVersion({
        versionNumber: 2,
        result: initialResult(),
        decisions: { confirmations: [] },
        request: body.planning_request,
        submission: { ...onboardingSubmission(), submission_id: body.planning_request.source_submission_id },
        changeReason: body.change_reason,
        source: 'adjustment',
        created: '2027-01-02T11:00:00.000Z',
      });
      const plan = makePlan(newVersion, {
        revision: 3,
        updated_at: '2027-01-02T11:00:00.000Z',
        versions: state.currentPlan.versions.concat([{
          version_number: 2,
          version_id: newVersion.version_id,
          created_at: newVersion.created_at,
          change_reason: newVersion.change_reason,
          source: 'adjustment',
        }]),
      });
      state.currentVersion = newVersion;
      state.currentPlan = plan;
      state.currentFeedback = [];
      state.versionFeedback[2] = [];
      state.versionSnapshots[2] = structuredClone(newVersion);
      state.versionGenerations[2] = [];
      state.plans = [plan];
      return response(200, {
        scheduling_result: newVersion.scheduling_result,
        assessment_placeholders: newVersion.assessment_placeholders,
        plan,
        current_version: newVersion,
        plan_id: plan.plan_id,
        version_number: 2,
        version_id: newVersion.version_id,
        revision: plan.revision,
        session_feedback: [],
        latest_generation: null,
      });
    }
    if (url === '/api/plans/plan-1/decisions' && method === 'POST') {
      state.requests.push({ url, body });
      const result = resultWithDecision(initialResult(), body.rider_decisions);
      const decisions = body.rider_decisions;
      const version = { ...state.currentVersion, scheduling_result: result, rider_decisions: decisions };
      const plan = { ...state.currentPlan, revision: state.currentPlan.revision + 1, status: result.status, updated_at: '2027-01-02T10:30:00.000Z' };
      state.currentVersion = version;
      state.currentPlan = plan;
      state.versionSnapshots[version.version_number] = structuredClone(version);
      state.plans = [plan];
      return response(200, {
        scheduling_result: result,
        assessment_placeholders: version.assessment_placeholders,
        plan,
        current_version: version,
        plan_id: plan.plan_id,
        version_number: version.version_number,
        version_id: version.version_id,
        revision: plan.revision,
        session_feedback: state.currentFeedback,
        latest_generation: latestGenerationFor(version, plan),
      });
    }
    if (url === '/api/plans/plan-1/session-feedback' && method === 'POST') {
      state.requests.push({ url, body });
      if (state.failFeedback > 0) {
        state.failFeedback -= 1;
        return response(500, { error: 'internal_error', message: 'Simulated feedback save failure.' });
      }
      if (state.feedbackConflicts > 0) {
        state.feedbackConflicts -= 1;
        const bumped = {
          ...state.currentPlan,
          revision: state.currentPlan.revision + 1,
          updated_at: '2027-01-02T10:39:00.000Z',
        };
        state.currentPlan = bumped;
        state.plans = [bumped];
        return response(409, { error: 'conflict', message: 'saved plan revision does not match expected revision' });
      }
      if (body.expected_revision !== state.currentPlan.revision) {
        return response(409, { error: 'conflict', message: 'saved plan revision does not match expected revision' });
      }
      const keyOf = (identity) => (identity.alternative_id
        ? `${identity.session_key}|alternative:${identity.alternative_id}`
        : `${identity.session_key}|slot:${identity.slot_id}`);
      const existing = state.currentFeedback.find(
        (item) => keyOf(item.session_identity) === keyOf(body.session_identity),
      );
      const now = '2027-01-02T10:40:00.000Z';
      let record;
      if (existing) {
        record = {
          ...existing,
          status: body.status,
          updated_at: now,
        };
        if (body.clear_rpe) delete record.rpe;
        else if (body.rpe !== undefined) record.rpe = body.rpe;
      } else {
        state.feedbackCounter += 1;
        record = {
          contract_version: '0.1.0',
          feedback_id: `feedback-${state.feedbackCounter}`,
          plan_id: state.currentPlan.plan_id,
          version_id: state.currentVersion.version_id,
          version_number: state.currentVersion.version_number,
          rider_id: RIDER_ID,
          session_identity: body.session_identity,
          status: body.status,
          source: 'manual',
          source_version_id: state.currentVersion.version_id,
          source_version_number: state.currentVersion.version_number,
          created_at: now,
          updated_at: now,
          ...(body.rpe !== undefined ? { rpe: body.rpe } : {}),
        };
      }
      state.currentFeedback = existing
        ? state.currentFeedback.map((item) => (item.feedback_id === record.feedback_id ? record : item))
        : [...state.currentFeedback, record];
      state.versionFeedback[state.currentVersion.version_number] = structuredClone(state.currentFeedback);
      const plan = {
        ...state.currentPlan,
        revision: state.currentPlan.revision + 1,
        updated_at: now,
      };
      state.currentPlan = plan;
      state.plans = [plan];
      return response(200, {
        scheduling_result: state.currentVersion.scheduling_result,
        assessment_placeholders: state.currentVersion.assessment_placeholders,
        plan,
        current_version: state.currentVersion,
        plan_id: plan.plan_id,
        version_number: state.currentVersion.version_number,
        version_id: state.currentVersion.version_id,
        revision: plan.revision,
        session_feedback: state.currentFeedback,
        latest_generation: latestGenerationFor(state.currentVersion, plan),
      });
    }
    if (url === '/api/plans/plan-1/generate' && method === 'POST') {
      state.requests.push({ url, body });
      if (state.failGeneration > 0) {
        state.failGeneration -= 1;
        return response(500, { error: 'internal_error', message: 'Simulated generation failure.' });
      }
      if (state.generationConflicts > 0) {
        state.generationConflicts -= 1;
        const bumped = {
          ...state.currentPlan,
          revision: state.currentPlan.revision + 1,
          updated_at: '2027-01-02T10:44:00.000Z',
        };
        state.currentPlan = bumped;
        state.plans = [bumped];
        return response(409, { error: 'conflict', message: 'saved plan revision does not match expected revision' });
      }
      if (body.expected_revision !== state.currentPlan.revision) {
        return response(409, { error: 'conflict', message: 'saved plan revision does not match expected revision' });
      }
      if (Object.prototype.hasOwnProperty.call(body, 'engine_input') || Object.prototype.hasOwnProperty.call(body, 'engine_output')) {
        return response(400, { error: 'invalid_request_shape', message: 'Generated inputs are derived server-side.' });
      }
      const record = buildMockGeneration();
      state.versionGenerations[state.currentVersion.version_number] = [
        ...(state.versionGenerations[state.currentVersion.version_number] || []),
        record,
      ];
      const plan = {
        ...state.currentPlan,
        revision: state.currentPlan.revision + 1,
        updated_at: '2027-01-02T10:50:00.000Z',
      };
      state.currentPlan = plan;
      state.plans = [plan];
      const latest = latestGenerationFor(state.currentVersion, plan, { record });
      return response(200, {
        scheduling_result: state.currentVersion.scheduling_result,
        assessment_placeholders: state.currentVersion.assessment_placeholders,
        plan,
        current_version: state.currentVersion,
        plan_id: plan.plan_id,
        version_number: state.currentVersion.version_number,
        version_id: state.currentVersion.version_id,
        revision: plan.revision,
        session_feedback: state.currentFeedback,
        latest_generation: latest,
        generation: latest,
      });
    }
    if (url === '/api/karoo/auth-status' && method === 'GET') {
      return response(200, { configured: true, authorized: true, expires_at: null });
    }
    const karooPreviewMatch = url.match(/^\/api\/plans\/plan-1\/versions\/(\d+)\/workouts\/([^/]+)\/karoo-export-preview$/);
    if (karooPreviewMatch && method === 'GET') {
      const versionNumber = Number(karooPreviewMatch[1]);
      const workoutId = decodeURIComponent(karooPreviewMatch[2]);
      const latest = latestGenerationFor(state.currentVersion, state.currentPlan);
      const workout = latest?.engine_output?.workouts?.find((item) => item.workout_id === workoutId);
      const session = latest?.engine_output?.sessions?.find((item) => item.workout_id === workoutId);
      if (!workout || !session) return response(404, { error: 'not_found' });
      const convertedSteps = workout.steps.map((step) => ({
        type: 'steady',
        duration_seconds: step.duration_seconds,
        power: step.target.power_ftp_fraction,
      }));
      const karooWorkout = {
        name: `${workout.name} [draft/test-only]`,
        description: `TrainAIR draft/test-only (synthetic, non-actionable). p=plan-1 v=${versionNumber} g=${latest.generation_id} s=${session.session_key} w=${workoutId}`,
        author: 'TrainAIR local prototype',
        steps: convertedSteps,
      };
      const preview = {
        plan_id: 'plan-1',
        plan_version_id: state.currentVersion.version_id,
        plan_version_number: versionNumber,
        generation_id: latest.generation_id,
        generation_input_hash: latest.input_hash,
        rider_id: RIDER_ID,
        session_key: session.session_key,
        session_id: session.session_id,
        workout_id: workoutId,
        planned_date: session.scheduled_date,
        source_workout_name: workout.name,
        workout_name: karooWorkout.name,
        workout_description: karooWorkout.description,
        workout_author: karooWorkout.author,
        source_steps: workout.steps,
        converted_steps: convertedSteps,
        karoo_workout: karooWorkout,
        karoo_create_arguments: {
          workout: karooWorkout,
          planned_date: session.scheduled_date,
          confirm: true,
        },
        provenance: { draft: true, synthetic: true, test_only: true },
        source_hash: 'mock-source-hash',
      };
      const lastKnown = state.karooExports.find((item) => item.workout_id === workoutId) || null;
      return response(200, { preview, last_known_export: lastKnown });
    }
    const karooExportMatch = url.match(/^\/api\/plans\/plan-1\/versions\/(\d+)\/workouts\/([^/]+)\/karoo-export$/);
    if (karooExportMatch && method === 'POST') {
      state.requests.push({ url, body });
      const workoutId = decodeURIComponent(karooExportMatch[2]);
      const latest = latestGenerationFor(state.currentVersion, state.currentPlan);
      const existing = state.karooExports.find(
        (item) => item.workout_id === workoutId && item.source_hash === body.source_hash,
      );
      if (existing) {
        return response(200, {
          plan: state.currentPlan,
          current_version: state.currentVersion,
          latest_generation: latest,
          karoo_exports: state.karooExports,
          export: existing,
          idempotent_replay: true,
        });
      }
      if (body.confirm !== true) return response(422, { error: 'CONFIRMATION_REQUIRED' });
      if (body.source_hash !== 'mock-source-hash') return response(409, { error: 'SOURCE_HASH_MISMATCH' });
      if (body.expected_revision !== state.currentPlan.revision) return response(409, { error: 'conflict' });
      if (Object.keys(body).some((key) => !['expected_revision', 'source_hash', 'confirm'].includes(key))) {
        return response(400, { error: 'invalid_request_shape' });
      }
      const previewResponse = await fetchMock(`/api/plans/plan-1/versions/1/workouts/${workoutId}/karoo-export-preview`, { method: 'GET' });
      const previewPayload = await previewResponse.json();
      const now = '2027-01-02T10:55:00.000Z';
      const record = {
        export_id: 'export-1',
        plan_id: 'plan-1',
        version_id: state.currentVersion.version_id,
        version_number: state.currentVersion.version_number,
        generation_id: latest.generation_id,
        rider_id: RIDER_ID,
        session_key: previewPayload.preview.session_key,
        session_id: previewPayload.preview.session_id,
        workout_id: workoutId,
        source_hash: body.source_hash,
        reviewed_payload: previewPayload.preview.karoo_workout,
        planned_date: previewPayload.preview.planned_date,
        provenance: { draft: true, synthetic: true, test_only: true },
        status: 'staged',
        confirmed_at: now,
        confirmed_revision: state.currentPlan.revision,
        hammerhead_workout_id: 'hh-workout-123',
        receipt: { id: 'hh-workout-123' },
        error_code: null,
        error_message: null,
        created_at: now,
        updated_at: now,
        last_known_state: true,
        synchronized: false,
        matches_current_source: true,
      };
      state.karooExports = [record, ...state.karooExports];
      const plan = {
        ...state.currentPlan,
        revision: state.currentPlan.revision + 1,
        updated_at: now,
      };
      state.currentPlan = plan;
      state.plans = [plan];
      return response(200, {
        plan,
        current_version: state.currentVersion,
        latest_generation: latest,
        karoo_exports: state.karooExports,
        export: record,
        idempotent_replay: false,
      });
    }
    if (url === '/api/plans' && method === 'GET') {
      return response(200, { plans: state.plans });
    }
    if (url === '/api/plans/plan-1' && method === 'GET') {
      return response(200, {
        plan: state.currentPlan,
        current_version: state.currentVersion,
        session_feedback: state.currentFeedback,
        latest_generation: latestGenerationFor(state.currentVersion, state.currentPlan),
      });
    }
    const versionMatch = url.match(/^\/api\/plans\/plan-1\/versions\/(\d+)$/);
    if (versionMatch && method === 'GET') {
      const snapshot = state.versionSnapshots[Number(versionMatch[1])];
      if (!snapshot) return response(404, { error: 'plan_not_found' });
      return response(200, {
        plan: state.currentPlan,
        version: snapshot,
        read_only: Number(versionMatch[1]) !== Number(state.currentPlan.current_version_number),
        session_feedback: state.versionFeedback[Number(versionMatch[1])] || [],
        latest_generation: latestGenerationFor(snapshot, state.currentPlan),
      });
    }
    return response(404, { error: 'not_found' });
  });
  vi.stubGlobal('fetch', fetchMock);
  return { fetchMock, state };
}

async function goToCalendarAndCreate(user) {
  render(<OnboardingFlow />);
  await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
  await user.click(screen.getByRole('button', { name: /continue/i }));
  await user.click(screen.getByRole('button', { name: /continue/i }));
  await user.click(screen.getByRole('button', { name: /continue/i }));
  await user.click(screen.getByRole('button', { name: /continue/i }));
  await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
  await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
  expect(await screen.findByRole('heading', { name: /onboarding complete/i })).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: /open scheduling calendar/i }));
  expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
  expect(await screen.findAllByTestId(/^candidate-card-/)).toHaveLength(4);
}

describe('Saved plans, resume and version history', () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  it('saves the actual onboarding submission, uses its ID, saves decisions, and restores after reload', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = createMockApi();
    await goToCalendarAndCreate(user);

    const onboardingCall = state.submissions[0];
    expect(onboardingCall.saved.submission_id).toBe('api-submission-1');
    const scheduleCall = state.requests.find((item) => item.url === '/api/schedule');
    expect(scheduleCall.body.planning_request.source_submission_id).toBe('api-submission-1');
    expect(scheduleCall.body.planning_request.confirmed_at).not.toBe('2026-12-27T10:00:00Z');
    expect(window.localStorage.getItem('trainair.lastPlanId')).toBe('plan-1');

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    expect(await screen.findByText('selected')).toBeInTheDocument();
    expect((await screen.findAllByText('confirmed')).length).toBeGreaterThan(0);
    const decisionCall = state.requests.find((item) => item.url === '/api/plans/plan-1/decisions');
    expect(decisionCall.body.expected_revision).toBe(1);
    expect(decisionCall.body.rider_decisions.confirmations[0]).toMatchObject({
      conflict_id: 'conflict-select-a',
      status: 'confirmed',
      selected_alternative_id: 'alt-a-mon',
    });
    expect(screen.getByText(/^Saved$/)).toBeInTheDocument();

    // Simulate a browser reload while the same saved plan remains in SQLite.
    cleanup();
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findByText('selected')).toBeInTheDocument();
    expect(screen.getAllByText('confirmed').length).toBeGreaterThan(0);
    expect(screen.getByText(/Revision/i)).toBeInTheDocument();
    const getCall = fetchMock.mock.calls.find(([url]) => url === '/api/plans/plan-1');
    expect(getCall).toBeTruthy();
    expect(screen.getByRole('button', { name: /saved plans/i })).toBeEnabled();
  });

  it('refreshes latest saved state after Saved plans -> Back and saves another decision with the latest revision', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = createMockApi();
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findAllByTestId(/^candidate-card-/)).toHaveLength(4);

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    expect(await screen.findByText('selected')).toBeInTheDocument();
    expect(screen.getAllByText('confirmed').length).toBeGreaterThan(0);
    expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/decisions')).toHaveLength(1);
    expect(state.requests.find((item) => item.url === '/api/plans/plan-1/decisions').body.expected_revision).toBe(1);
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Revision 2/);

    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    await screen.findByTestId('saved-plan-plan-1');
    const getCallsBeforeBack = fetchMock.mock.calls.filter(
      ([url, options = {}]) => url === '/api/plans/plan-1' && (options.method || 'GET') === 'GET',
    ).length;

    await user.click(screen.getByRole('button', { name: /^back$/i }));
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findByText('selected')).toBeInTheDocument();
    expect(screen.getAllByText('confirmed').length).toBeGreaterThan(0);
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Revision 2/);
    expect(fetchMock.mock.calls.filter(
      ([url, options = {}]) => url === '/api/plans/plan-1' && (options.method || 'GET') === 'GET',
    ).length).toBe(getCallsBeforeBack + 1);

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-06/i }));
    await waitFor(() => {
      expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/decisions')).toHaveLength(2);
    });
    const decisionCalls = state.requests.filter((item) => item.url === '/api/plans/plan-1/decisions');
    expect(decisionCalls[1].body.expected_revision).toBe(2);
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Revision 3/);
    expect(screen.getByTestId('candidate-card-alt-a-mon')).toHaveTextContent(/selected/);
    expect(screen.getByTestId('candidate-card-alt-b-wed')).toHaveTextContent(/selected/);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('saves, edits, clears and restores manual session status and RPE with weekly counts', async () => {
    const user = userEvent.setup();
    const { state } = createMockApi();
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    await screen.findAllByTestId(/^candidate-card-/);

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    const card = await screen.findByTestId('candidate-card-alt-a-mon');
    expect(await within(card).findByText('confirmed')).toBeInTheDocument();
    expect(screen.getByTestId('week-1-feedback-summary')).toHaveTextContent(
      'Scheduled: 1 · Completed: 0 · Skipped: 0 · Missed: 0',
    );

    const statusSelect = within(card).getByLabelText(/status$/i);
    const rpeInput = within(card).getByLabelText(/rpe for session/i);
    expect(statusSelect).toHaveValue('scheduled');
    await user.selectOptions(statusSelect, 'completed');
    await user.type(rpeInput, '7');
    await user.click(within(card).getByRole('button', { name: /save session feedback/i }));

    await waitFor(() => {
      expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback')).toHaveLength(1);
    });
    const saveCall = state.requests.find((item) => item.url === '/api/plans/plan-1/session-feedback');
    expect(saveCall.body).toEqual({
      session_identity: { session_key: 'session-a', alternative_id: 'alt-a-mon' },
      status: 'completed',
      rpe: 7,
      expected_revision: 2,
    });
    expect(await within(card).findByText(/^Saved$/)).toBeInTheDocument();
    expect(screen.getByTestId('week-1-feedback-summary')).toHaveTextContent(
      'Scheduled: 0 · Completed: 1 · Skipped: 0 · Missed: 0',
    );

    // Browser reload restores saved feedback from GET /api/plans/{id}.
    cleanup();
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    const reloadedCard = await screen.findByTestId('candidate-card-alt-a-mon');
    expect(within(reloadedCard).getByLabelText(/status$/i)).toHaveValue('completed');
    expect(within(reloadedCard).getByLabelText(/rpe for session/i)).toHaveValue(7);
    expect(screen.getByTestId('week-1-feedback-summary')).toHaveTextContent(
      'Scheduled: 0 · Completed: 1 · Skipped: 0 · Missed: 0',
    );

    // Edit status and explicitly clear RPE (never send rpe: null).
    await user.selectOptions(within(reloadedCard).getByLabelText(/status$/i), 'skipped');
    await user.click(within(reloadedCard).getByRole('button', { name: /clear rpe/i }));
    await waitFor(() => {
      expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback')).toHaveLength(2);
    });
    const clearCall = state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback')[1];
    expect(clearCall.body).toEqual({
      session_identity: { session_key: 'session-a', alternative_id: 'alt-a-mon' },
      status: 'skipped',
      clear_rpe: true,
      expected_revision: 3,
    });
    await waitFor(() => {
      expect(within(reloadedCard).getByLabelText(/status$/i)).toHaveValue('skipped');
      expect(within(reloadedCard).getByLabelText(/rpe for session/i)).toHaveValue(null);
    });
    expect(within(reloadedCard).queryByRole('button', { name: /clear rpe/i })).not.toBeInTheDocument();
    expect(screen.getByTestId('week-1-feedback-summary')).toHaveTextContent(
      'Scheduled: 0 · Completed: 0 · Skipped: 1 · Missed: 0',
    );

    // Saved plans -> Back refreshes the latest feedback and current revision.
    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    await screen.findByTestId('saved-plan-plan-1');
    await user.click(screen.getByRole('button', { name: /^back$/i }));
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    const backCard = await screen.findByTestId('candidate-card-alt-a-mon');
    expect(within(backCard).getByLabelText(/status$/i)).toHaveValue('skipped');
    expect(within(backCard).getByLabelText(/rpe for session/i)).toHaveValue(null);
  });

  it('validates RPE 1-10 and retries a failed session feedback save', async () => {
    const user = userEvent.setup();
    const { state } = createMockApi({ feedbackFailures: 1 });
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    await screen.findAllByTestId(/^candidate-card-/);
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    const card = await screen.findByTestId('candidate-card-alt-a-mon');
    await within(card).findByText('confirmed');
    await user.selectOptions(within(card).getByLabelText(/status$/i), 'missed');
    const rpeInput = within(card).getByLabelText(/rpe for session/i);

    for (const invalid of ['0', '11', '1.5']) {
      await user.clear(rpeInput);
      await user.type(rpeInput, invalid);
      await user.click(within(card).getByRole('button', { name: /save session feedback/i }));
      expect(await within(card).findByText(/whole number from 1 to 10/i)).toBeInTheDocument();
      expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback')).toHaveLength(0);
    }

    await user.clear(rpeInput);
    await user.type(rpeInput, '7');
    await user.click(within(card).getByRole('button', { name: /save session feedback/i }));
    expect(await within(card).findByText(/save failed/i)).toBeInTheDocument();
    expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback')).toHaveLength(1);
    await user.click(within(card).getByRole('button', { name: /retry save/i }));
    expect(await within(card).findByText(/^Saved$/)).toBeInTheDocument();
    const feedbackCalls = state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback');
    expect(feedbackCalls).toHaveLength(2);
    expect(feedbackCalls[1].body).toMatchObject({ status: 'missed', rpe: 7, expected_revision: 2 });
    expect(screen.getByTestId('week-1-feedback-summary')).toHaveTextContent(
      'Scheduled: 0 · Completed: 0 · Skipped: 0 · Missed: 1',
    );
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('refreshes the latest revision before retrying feedback after a 409 conflict', async () => {
    const user = userEvent.setup();
    const { state } = createMockApi({ feedbackConflicts: 1 });
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    await screen.findAllByTestId(/^candidate-card-/);
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    const card = await screen.findByTestId('candidate-card-alt-a-mon');
    await within(card).findByText('confirmed');
    await user.selectOptions(within(card).getByLabelText(/status$/i), 'completed');
    await user.type(within(card).getByLabelText(/rpe for session/i), '7');
    await user.click(within(card).getByRole('button', { name: /save session feedback/i }));
    expect(await within(card).findByText(/save failed/i)).toBeInTheDocument();
    expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback')).toHaveLength(1);
    await user.click(within(card).getByRole('button', { name: /retry save/i }));
    expect(await within(card).findByText(/^Saved$/)).toBeInTheDocument();
    const feedbackCalls = state.requests.filter((item) => item.url === '/api/plans/plan-1/session-feedback');
    expect(feedbackCalls).toHaveLength(2);
    expect(feedbackCalls[0].body.expected_revision).toBe(2);
    expect(feedbackCalls[1].body.expected_revision).toBe(3);
    expect(feedbackCalls[1].body).toMatchObject({ status: 'completed', rpe: 7 });
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Revision\s*4/);
  });

  it('includes session_key when keying feedback identities', () => {
    expect(identityKey({ session_key: 'session-a', alternative_id: 'shared-id' }))
      .not.toBe(identityKey({ session_key: 'session-b', alternative_id: 'shared-id' }));
    expect(identityKey({ session_key: 'session-a', slot_id: 'shared-slot' }))
      .not.toBe(identityKey({ session_key: 'session-b', slot_id: 'shared-slot' }));
  });

  it('shows recorded feedback read-only on an earlier version', async () => {
    const user = userEvent.setup();
    createMockApi();
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    await screen.findAllByTestId(/^candidate-card-/);
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    const card = await screen.findByTestId('candidate-card-alt-a-mon');
    await within(card).findByText('confirmed');
    await user.selectOptions(within(card).getByLabelText(/status$/i), 'completed');
    await user.type(within(card).getByLabelText(/rpe for session/i), '7');
    await user.click(within(card).getByRole('button', { name: /save session feedback/i }));
    await within(card).findByText(/^Saved$/);

    await user.click(screen.getByRole('button', { name: /adjust inputs/i }));
    await user.clear(screen.getByLabelText(/max sessions per week/i));
    await user.type(screen.getByLabelText(/max sessions per week/i), '5');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.type(screen.getByLabelText(/change reason/i), 'Historical feedback check');
    await user.click(screen.getByRole('button', { name: /confirm adjustment and create new version/i }));
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Version 2/);

    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /open version 1 \(read-only\)/i }));
    expect(await screen.findByText(/Viewing version 1/i)).toBeInTheDocument();
    const historicalCard = await screen.findByTestId('candidate-card-alt-a-mon');
    expect(within(historicalCard).getByText(/Recorded status:/i)).toHaveTextContent('Completed');
    expect(within(historicalCard).getByText(/RPE 7/)).toBeInTheDocument();
    expect(within(historicalCard).queryByRole('combobox')).not.toBeInTheDocument();
    expect(within(historicalCard).queryByRole('button', { name: /save session feedback/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /adjust inputs/i })).not.toBeInTheDocument();
  });

  it('preserves unsaved adjustment inputs and adjustment mode when Saved plans is closed with Back', async () => {
    const user = userEvent.setup();
    const { state } = createMockApi();
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /adjust inputs/i }));
    expect(screen.getByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/max sessions per week/i)).toHaveValue(4);
    await user.clear(screen.getByLabelText(/max sessions per week/i));
    await user.type(screen.getByLabelText(/max sessions per week/i), '5');

    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    await screen.findByTestId('saved-plan-plan-1');
    await user.click(screen.getByRole('button', { name: /^back$/i }));
    expect(await screen.findByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/max sessions per week/i)).toHaveValue(5);

    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/change reason/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /confirm adjustment and create new version/i })).toBeInTheDocument();
    expect(state.requests.some((item) => item.body.plan_id === 'plan-1')).toBe(false);
  });

  it('requires a change reason, creates version 2, and opens version 1 read-only', async () => {
    const user = userEvent.setup();
    const { state } = createMockApi({ submissionSeed: 1 });
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /adjust inputs/i }));
    expect(screen.getByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/max sessions per week/i)).toHaveValue(4);
    await user.clear(screen.getByLabelText(/max sessions per week/i));
    await user.type(screen.getByLabelText(/max sessions per week/i), '5');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/change reason/i)).toBeInTheDocument();

    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.click(screen.getByRole('button', { name: /confirm adjustment and create new version/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/change reason/i);
    expect(state.requests.some((item) => item.body.plan_id === 'plan-1')).toBe(false);

    await user.type(screen.getByLabelText(/change reason/i), 'Raise weekly session cap');
    await user.click(screen.getByRole('button', { name: /confirm adjustment and create new version/i }));
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    const adjustment = state.requests.find((item) => item.body.plan_id === 'plan-1');
    expect(adjustment.body).toMatchObject({
      plan_id: 'plan-1',
      expected_revision: 1,
      expected_version: 1,
      change_reason: 'Raise weekly session cap',
    });
    expect(adjustment.body.planning_request.source_submission_id).toBe('api-submission-2');
    expect(adjustment.body.planning_request.hard_constraints.max_sessions_per_week).toBe(5);
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Version 2/);

    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    const planCard = await screen.findByTestId('saved-plan-plan-1');
    expect(planCard).toHaveTextContent(/Raise weekly session cap/);
    expect(planCard).toHaveTextContent(/0\.2\.0-test/);
    expect(planCard).toHaveTextContent(/2027-01-02T10:00:00\.000Z/);
    expect(planCard).toHaveTextContent(/2027-01-02T11:00:00\.000Z/);
    await user.click(screen.getByRole('button', { name: /open version 1 \(read-only\)/i }));
    expect(await screen.findByText(/Viewing version 1/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /adjust inputs/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /choose option/i })).not.toBeInTheDocument();

    // Returning from an earlier read-only version through Saved plans -> Back must
    // fetch and restore the latest current version, not the stale read-only snapshot.
    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    await screen.findByTestId('saved-plan-plan-1');
    await user.click(screen.getByRole('button', { name: /^back$/i }));
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: /adjust inputs/i })).toBeInTheDocument();
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Version 2/);
    expect(screen.queryByText(/Viewing version 1/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    await screen.findByTestId('saved-plan-plan-1');
    await user.click(screen.getByRole('button', { name: /open version 1 \(read-only\)/i }));
    expect(await screen.findByText(/Viewing version 1/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /back to current plan/i }));
    expect(await screen.findByRole('button', { name: /adjust inputs/i })).toBeInTheDocument();
    expect(screen.getByLabelText('Saved plan details')).toHaveTextContent(/Version 2/);
  });

  it('shows save failure and retries without dropping the selected state', async () => {
    const user = userEvent.setup();
    const { fetchMock, state } = createMockApi();
    await goToCalendarAndCreate(user);
    let failures = 1;
    fetchMock.mockImplementation(async (url, options = {}) => {
      if (url === '/api/plans/plan-1/decisions') {
        if (failures > 0) {
          failures -= 1;
          return response(409, { error: 'conflict', message: 'Saved plan changed; reload and retry.' });
        }
        const body = JSON.parse(options.body);
        const result = resultWithDecision(initialResult(), body.rider_decisions);
        return response(200, {
          scheduling_result: result,
          assessment_placeholders: state.currentVersion.assessment_placeholders,
          plan: { ...state.currentPlan, revision: 2 },
          current_version: { ...state.currentVersion, scheduling_result: result, rider_decisions: body.rider_decisions },
          revision: 2,
        });
      }
      return response(404, { error: 'not_found' });
    });
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/Save failed/i);
    expect(screen.getByRole('button', { name: /retry save/i })).toBeInTheDocument();
    expect(screen.queryByText('selected')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /retry save/i }));
    expect(await screen.findByText('selected')).toBeInTheDocument();
    expect(screen.getAllByText('confirmed').length).toBeGreaterThan(0);
  });

  it('shows saved-plans loading and empty states and load-failure recovery', async () => {
    const user = userEvent.setup();
    let resolveList;
    const listPromise = new Promise((resolve) => { resolveList = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (url) => {
      if (url === '/api/plans') return listPromise;
      return response(404, { error: 'not_found' });
    }));
    render(<OnboardingFlow />);
    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    expect(screen.getByText(/Loading saved plans/i)).toBeInTheDocument();
    resolveList(response(200, { plans: [] }));
    expect(await screen.findByText(/No saved plans yet/i)).toBeInTheDocument();

    cleanup();
    window.localStorage.setItem('trainair.lastPlanId', 'plan-missing');
    vi.stubGlobal('fetch', vi.fn(async () => response(500, { error: 'internal_error', message: 'API unavailable' })));
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /unable to load saved plan/i })).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/API unavailable/i);
    await user.click(screen.getByRole('button', { name: /start new onboarding/i }));
    expect(await screen.findByRole('heading', { name: /profile/i })).toBeInTheDocument();
    expect(window.localStorage.getItem('trainair.lastPlanId')).toBeNull();
  });

  it('loads saved plans view failure and retries', async () => {
    const user = userEvent.setup();
    let attempts = 0;
    vi.stubGlobal('fetch', vi.fn(async () => {
      attempts += 1;
      if (attempts === 1) return response(500, { error: 'internal_error', message: 'Cannot list plans' });
      return response(200, { plans: [] });
    }));
    render(<OnboardingFlow />);
    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByText(/Unable to load saved plans/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /retry/i }));
    expect(await screen.findByText(/No saved plans yet/i)).toBeInTheDocument();
  });

  it('generates draft workouts on confirmed dates, retries failure, survives reload, and marks stale after decision changes', async () => {
    const user = userEvent.setup();
    const { state } = createMockApi({ generationFailures: 1 });
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findAllByTestId(/^candidate-card-/)).toHaveLength(4);

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    const confirmedCard = await screen.findByTestId('candidate-card-alt-a-mon');
    await within(confirmedCard).findByText('confirmed');

    await user.click(screen.getByRole('button', { name: /^generate draft$/i }));
    expect(await screen.findByTestId('generation-error')).toHaveTextContent(/Generate draft failed/i);
    expect(screen.getByRole('button', { name: /retry generate/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /retry generate/i }));
    expect(await screen.findByText('Draft saved')).toBeInTheDocument();
    const generatedCard = screen.getByTestId('candidate-card-alt-a-mon');
    const panel = await within(generatedCard).findByLabelText('Generated draft workout');
    expect(panel).toHaveTextContent(/Synthetic draft session-a/);
    expect(panel).toHaveTextContent(/Endurance draft session-a/);
    expect(panel).toHaveTextContent(/2027-01-04/);
    expect(panel).toHaveTextContent(/45 min/);
    expect(panel).toHaveTextContent(/56–75% FTP/);
    expect(panel).toHaveTextContent(/Draft\/test-only/);
    expect(within(screen.getByTestId('candidate-card-alt-a-tue')).queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
    expect(within(screen.getByTestId('candidate-card-alt-b-wed')).queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
    expect(within(screen.getByTestId('candidate-card-alt-b-thu')).queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^regenerate draft$/i })).toBeInTheDocument();
    expect(state.requests.filter((item) => item.url === '/api/plans/plan-1/generate')).toHaveLength(2);

    // Status/RPE feedback must not make the generation stale.
    await user.selectOptions(within(generatedCard).getByLabelText(/status$/i), 'completed');
    await user.click(within(generatedCard).getByRole('button', { name: /save session feedback/i }));
    await within(generatedCard).findByText(/^Saved$/);
    expect(screen.queryByTestId('generation-stale')).not.toBeInTheDocument();
    expect(within(generatedCard).getByLabelText('Generated draft workout')).toBeInTheDocument();
    expect(within(generatedCard).getByRole('button', { name: /review and send to karoo/i })).toBeInTheDocument();

    // Reload restores the saved generation and workouts.
    cleanup();
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    const reloadedCard = await screen.findByTestId('candidate-card-alt-a-mon');
    expect(await within(reloadedCard).findByLabelText('Generated draft workout')).toHaveTextContent(/Synthetic draft session-a/);
    expect(screen.getByRole('button', { name: /^regenerate draft$/i })).toBeInTheDocument();
    expect(screen.queryByTestId('generation-stale')).not.toBeInTheDocument();

    // A scheduling decision change marks the generation stale and hides stale workouts.
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-06/i }));
    const stale = await screen.findByTestId('generation-stale');
    expect(stale).toHaveTextContent(/stale because scheduling decisions changed/i);
    expect(screen.queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^regenerate draft$/i }));
    expect(await screen.findByText('Draft saved')).toBeInTheDocument();
    await waitFor(() => {
      expect(within(screen.getByTestId('candidate-card-alt-a-mon')).getByLabelText('Generated draft workout')).toBeInTheDocument();
      expect(within(screen.getByTestId('candidate-card-alt-b-wed')).getByLabelText('Generated draft workout')).toBeInTheDocument();
    });
    expect(screen.queryByTestId('generation-stale')).not.toBeInTheDocument();
    expect(within(screen.getByTestId('candidate-card-alt-a-tue')).queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
    expect(within(screen.getByTestId('candidate-card-alt-b-thu')).queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
  });

  it('opens Karoo review from an eligible generated draft and sends only after explicit confirmation', async () => {
    const user = userEvent.setup();
    const { state } = createMockApi();
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findAllByTestId(/^candidate-card-/)).toHaveLength(4);
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    const confirmedCard = await screen.findByTestId('candidate-card-alt-a-mon');
    await within(confirmedCard).findByText('confirmed');
    await user.click(screen.getByRole('button', { name: /^generate draft$/i }));
    expect(await screen.findByText('Draft saved')).toBeInTheDocument();
    const generatedCard = screen.getByTestId('candidate-card-alt-a-mon');
    const expectedRevision = state.currentPlan.revision;
    await user.click(within(generatedCard).getByRole('button', { name: /review and send to karoo/i }));
    const review = await screen.findByTestId('karoo-export-review');
    expect(await screen.findByTestId('karoo-export-status')).toHaveTextContent(/Ready — review the exact workout and confirm/i);
    expect(within(review).getByText(/Generated draft \/ test-only workout — synthetic and non-actionable/i)).toBeInTheDocument();
    expect(within(review).getByTestId('karoo-payload')).toHaveTextContent('"power": 0.655');
    expect(within(review).getByTestId('karoo-payload')).toHaveTextContent('"planned_date": "2027-01-04"');
    const confirmButton = screen.getByRole('button', { name: /Confirm and send to Karoo/i });
    expect(confirmButton).toBeDisabled();
    expect(state.requests.filter((item) => item.url.endsWith('/karoo-export'))).toHaveLength(0);
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm sending this one workout/i }));
    await user.click(confirmButton);
    expect(await screen.findByTestId('karoo-staged-success')).toHaveTextContent(
      'Staged on Karoo. Open Workouts on your Karoo and start it when ready.',
    );
    const exportRequests = state.requests.filter((item) => item.url.endsWith('/karoo-export'));
    expect(exportRequests).toHaveLength(1);
    expect(Object.keys(exportRequests[0].body).sort()).toEqual(['confirm', 'expected_revision', 'source_hash']);
    expect(exportRequests[0].body).toEqual({
      expected_revision: expectedRevision,
      source_hash: 'mock-source-hash',
      confirm: true,
    });
    expect(within(generatedCard).getByLabelText(/status$/i)).toHaveValue('scheduled');
    expect(within(generatedCard).getByTestId(/^karoo-last-known-/)).toHaveTextContent(
      'Last known export state: staged on Karoo.',
    );
    expect(within(review).getByTestId('karoo-last-known')).toHaveTextContent('not a live synchronization check');

    // A regenerated draft with the same deterministic workout_id must not show
    // the earlier generation's last-known export state on its card.
    await user.click(screen.getByRole('button', { name: /^regenerate draft$/i }));
    expect(await screen.findByText('Draft saved')).toBeInTheDocument();
    expect(within(generatedCard).queryByTestId(/^karoo-last-known-/)).not.toBeInTheDocument();
  });

  it('generates a draft after confirming all calendar placements and keeps confirmed cards visible', async () => {
    const user = userEvent.setup();
    createMockApi();
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findAllByTestId(/^candidate-card-/)).toHaveLength(4);
    expect(screen.getByRole('button', { name: /^generate draft$/i })).toBeDisabled();

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    await within(await screen.findByTestId('candidate-card-alt-a-mon')).findByText('confirmed');
    expect(screen.getByRole('button', { name: /^generate draft$/i })).toBeEnabled();
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-06/i }));
    const cardB = await screen.findByTestId('candidate-card-alt-b-wed');
    await within(cardB).findByText('confirmed');

    // All selections confirmed still blocks runtime ready_for_engine but preserves
    // confirmed cards/placement context for draft generation.
    expect(screen.getByText(/Status: blocked/)).toBeInTheDocument();
    expect(screen.getByTestId('candidate-card-alt-a-mon')).toBeInTheDocument();
    expect(screen.getByTestId('candidate-card-alt-b-wed')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /^generate draft$/i }));
    expect(await screen.findByText('Draft saved')).toBeInTheDocument();
    await waitFor(() => {
      expect(within(screen.getByTestId('candidate-card-alt-a-mon')).getByLabelText('Generated draft workout')).toHaveTextContent(/Synthetic draft session-a/);
      expect(within(screen.getByTestId('candidate-card-alt-b-wed')).getByLabelText('Generated draft workout')).toHaveTextContent(/Synthetic draft session-b/);
    });
    expect(within(screen.getByTestId('candidate-card-alt-a-tue')).queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
    expect(within(screen.getByTestId('candidate-card-alt-b-thu')).queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
  });

  it('starts a new version without a generation and shows earlier generations read-only', async () => {
    const user = userEvent.setup();
    createMockApi({ submissionSeed: 1 });
    window.localStorage.setItem('trainair.lastPlanId', 'plan-1');
    render(<OnboardingFlow />);
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findAllByTestId(/^candidate-card-/)).toHaveLength(4);

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    const confirmedCard = await screen.findByTestId('candidate-card-alt-a-mon');
    await within(confirmedCard).findByText('confirmed');
    await user.click(screen.getByRole('button', { name: /^generate draft$/i }));
    expect(await screen.findByText('Draft saved')).toBeInTheDocument();
    expect(within(screen.getByTestId('candidate-card-alt-a-mon')).getByLabelText('Generated draft workout')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /adjust inputs/i }));
    await user.clear(screen.getByLabelText(/max sessions per week/i));
    await user.type(screen.getByLabelText(/max sessions per week/i), '5');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.type(screen.getByLabelText(/change reason/i), 'Regenerate on version 2');
    await user.click(screen.getByRole('button', { name: /confirm adjustment and create new version/i }));
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
    expect(await screen.findByLabelText('Saved plan details')).toHaveTextContent(/Version 2/);
    await waitFor(() => {
      expect(screen.queryByLabelText('Generated draft workout')).not.toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /^generate draft$/i })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /saved plans/i }));
    expect(await screen.findByRole('heading', { name: /saved plans/i })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /open version 1 \(read-only\)/i }));
    expect(await screen.findByText(/Viewing version 1/i)).toBeInTheDocument();
    const historicalCard = await screen.findByTestId('candidate-card-alt-a-mon');
    expect(within(historicalCard).getByLabelText('Generated draft workout')).toHaveTextContent(/Synthetic draft session-a/);
    expect(screen.queryByRole('button', { name: /generate draft|regenerate draft/i })).not.toBeInTheDocument();
    expect(screen.queryByTestId('generation-stale')).not.toBeInTheDocument();
  });
});
