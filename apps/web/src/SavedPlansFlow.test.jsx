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

function resultWithDecision(result, decisions) {
  const selectedByConflict = new Map(decisions.confirmations.map((item) => [item.conflict_id, item]));
  return {
    ...result,
    result_id: `result-after-${decisions.confirmations.length}`,
    confirmations: result.confirmations.map((confirmation) => {
      const decision = selectedByConflict.get(confirmation.conflict_id);
      if (!decision) return confirmation;
      return {
        ...confirmation,
        status: decision.status,
        explicit_rider_confirmation: decision.explicit_rider_confirmation,
        ...(decision.status === 'confirmed' ? { confirmed_at: decision.confirmed_at } : {}),
        ...(decision.selected_alternative_id ? { selected_alternative_id: decision.selected_alternative_id } : {}),
      };
    }),
  };
}

function createMockApi({
  initialStatus = 'confirmation_required',
  submissionSeed = 0,
  feedbackFailures = 0,
  feedbackConflicts = 0,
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
  };
  state.currentPlan = makePlan(state.currentVersion);
  state.plans = [state.currentPlan];
  state.versionSnapshots[1] = structuredClone(state.currentVersion);
  let submissionCounter = submissionSeed;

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
});
