import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { OnboardingFlow } from './OnboardingFlow';

const RIDER_ID = '11111111-1111-4111-8111-111111111111';
const SUBMISSION_ID = '44444444-4444-4444-8444-444444444444';
const RULE_HASH = 'sha256:' + 'b'.repeat(64);

function alternative(alternativeId, sessionKey, date, weekday, requiresConfirmation = false) {
  return {
    alternative_id: alternativeId,
    session_key: sessionKey,
    week: 1,
    scheduled_date: date,
    weekday,
    duration_minutes: 45,
    duration_source: {
      rule_set_id: 'ffffffff-ffff-4fff-8fff-ffffffffffff',
      rule_set_version: '0.2.0-test',
      content_hash: RULE_HASH,
      approval_status: 'test-only',
      duration_rule: 'session_duration_minutes',
      duration_rule_status: 'test-only',
    },
    environment: 'outdoor',
    requires_explicit_rider_confirmation: requiresConfirmation,
  };
}

function baseResult(overrides = {}) {
  return {
    result_version: '0.2.0',
    result_id: '77777777-7777-4777-8777-777777777777',
    request_id: '66666666-6666-4666-8666-666666666666',
    rider_id: RIDER_ID,
    source_submission_id: SUBMISSION_ID,
    plan_start_date: '2027-01-04',
    input_hash: 'sha256:' + 'a'.repeat(64),
    synthetic: true,
    test_only: true,
    status: 'confirmation_required',
    rule_set_reference: {
      rule_set_id: 'ffffffff-ffff-4fff-8fff-ffffffffffff',
      rule_set_version: '0.2.0-test',
      content_hash: RULE_HASH,
      approval_status: 'test-only',
    },
    conflicts: [],
    confirmations: [],
    placement_alternatives: [],
    planned_slots: [],
    ...overrides,
  };
}

function apiResponse(result) {
  return {
    ok: true,
    json: async () => ({
      scheduling_result: result,
      assessment_placeholders: [
        { timing: 'start', week: 1 },
        { timing: 'week_8', week: 8 },
      ],
      fixture: {
        synthetic: true,
        test_only: true,
        rule_set_id: 'ffffffff-ffff-4fff-8fff-ffffffffffff',
        rule_set_version: '0.2.0-test',
      },
    }),
  };
}

function mockSchedulingApi(handler) {
  const requests = [];
  let submissionCount = 0;
  const fetchMock = vi.fn(async (url, options) => {
    const body = options?.body ? JSON.parse(options.body) : {};
    if (url === '/api/onboarding') {
      submissionCount += 1;
      return {
        ok: true,
        json: async () => ({
          submission_id: `api-submission-${submissionCount}`,
          rider_id: body.rider_id,
          confirmed_at: '2027-01-01T10:00:00Z',
          submission_status: 'confirmed',
        }),
      };
    }
    requests.push({ url, body });
    return handler(body, requests.length - 1, url);
  });
  vi.stubGlobal('fetch', fetchMock);
  return { fetchMock, requests };
}

async function goToBasics(user) {
  render(<OnboardingFlow />);
  await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
  await user.click(screen.getByRole('button', { name: /continue/i }));
  await user.click(screen.getByRole('button', { name: /continue/i }));
  expect(screen.getByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();
}

async function confirmOnboardingAndOpenCalendar(user) {
  await user.click(screen.getByRole('button', { name: /continue/i }));
  await user.click(screen.getByRole('button', { name: /continue/i }));
  expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
  await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
  await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
  expect(await screen.findByRole('heading', { name: /onboarding complete/i })).toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: /open scheduling calendar/i }));
  expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();
}

describe('OnboardingFlow scheduling calendar', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  function twoSessionInitialResult() {
    const sessionA = 'session-a';
    const sessionB = 'session-b';
    return baseResult({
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
        alternative('alt-a-mon', sessionA, '2027-01-04', 'mon'),
        alternative('alt-a-tue', sessionA, '2027-01-05', 'tue', true),
        alternative('alt-b-wed', sessionB, '2027-01-06', 'wed'),
        alternative('alt-b-thu', sessionB, '2027-01-07', 'thu', true),
      ],
    });
  }

  it('collects planning inputs, shows candidates and placeholders, and explicitly selects one alternative', async () => {
    const user = userEvent.setup();
    const initial = twoSessionInitialResult();
    let postedAtConfirmation = '2026-12-27T10:00:00Z';
    const selected = baseResult({
      conflicts: initial.conflicts,
      confirmations: [
        {
          confirmation_id: 'confirmation-a',
          conflict_id: 'conflict-select-a',
          status: 'confirmed',
          explicit_rider_confirmation: true,
          confirmed_at: postedAtConfirmation,
          selected_alternative_id: 'alt-a-mon',
        },
        initial.confirmations[1],
      ],
      placement_alternatives: initial.placement_alternatives,
    });
    const { requests } = mockSchedulingApi((body) => (
      body.rider_decisions.confirmations.length === 0 ? apiResponse(initial) : apiResponse(selected)
    ));

    await goToBasics(user);
    expect(screen.getByLabelText(/plan start date/i)).toHaveValue('2027-01-04');
    await user.clear(screen.getByLabelText(/max sessions per week/i));
    await user.type(screen.getByLabelText(/max sessions per week/i), '5');
    await confirmOnboardingAndOpenCalendar(user);

    expect(await screen.findAllByTestId(/^candidate-card-/)).toHaveLength(4);
    expect(screen.getByText(/assessment placeholders count toward the weekly session cap/i)).toBeInTheDocument();
    expect(screen.getByText(/no assessment date, duration, or protocol is assigned/i)).toBeInTheDocument();
    expect(screen.getAllByText('candidate')).toHaveLength(4);
    expect(screen.queryByText('selected')).not.toBeInTheDocument();

    const first = requests[0];
    expect(first.url).toBe('/api/schedule');
    expect(first.body.planning_request).toMatchObject({
      contract_version: '0.4.0',
      structured_experience: 'Some structured rides',
      plan_start_date: '2027-01-04',
      hard_constraints: {
        blocked_dates: [],
        long_ride_day: 'sat',
        max_sessions_per_week: 5,
        equipment_capabilities: { indoor_setup: true },
      },
      soft_preferences: {
        weekday_targets: { mon: 60, tue: 0, wed: 60, thu: 0, fri: 0, sat: 120, sun: 60 },
        indoor_outdoor_preference: 'outdoor',
      },
    });
    expect(first.body.rider_decisions).toEqual({ confirmations: [] });

    await user.click(screen.getByRole('button', { name: /choose option 2027-01-04/i }));
    await screen.findByText('selected');

    const second = requests[1];
    expect(second.body.rider_decisions.confirmations).toHaveLength(1);
    const decision = second.body.rider_decisions.confirmations[0];
    expect(decision).toMatchObject({
      conflict_id: 'conflict-select-a',
      status: 'confirmed',
      explicit_rider_confirmation: true,
      selected_alternative_id: 'alt-a-mon',
    });
    expect(decision.confirmed_at).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/);
    postedAtConfirmation = decision.confirmed_at;

    const selectedCard = screen.getByTestId('candidate-card-alt-a-mon');
    expect(within(selectedCard).getByText('selected')).toBeInTheDocument();
    expect(within(selectedCard).getByText('confirmed')).toBeInTheDocument();
  });

  it('shows cap conflicts and lets the rider adjust inputs', async () => {
    const user = userEvent.setup();
    const capResult = baseResult({
      status: 'blocked',
      conflicts: [{
        conflict_id: 'conflict-cap',
        kind: 'hard_constraint',
        blocks_scheduling: true,
        rider_action: 'adjust_schedule',
        requires_explicit_rider_confirmation: false,
        requires_alternative_selection: false,
        reason_code: 'SESSION_CAP_EXCEEDED',
        message: 'Week 1 needs 5 sessions including 1 assessment placeholder(s), exceeding max_sessions_per_week=4.',
      }],
    });
    mockSchedulingApi(() => apiResponse(capResult));

    await goToBasics(user);
    await confirmOnboardingAndOpenCalendar(user);
    expect(await screen.findByText(/exceeding max_sessions_per_week=4/i)).toBeInTheDocument();
    expect(screen.getByText(/SESSION_CAP_EXCEEDED/i)).toBeInTheDocument();
    expect(screen.queryAllByTestId(/^candidate-card-/)).toHaveLength(0);

    await user.click(screen.getByRole('button', { name: /adjust inputs/i }));
    expect(screen.getByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/max sessions per week/i)).toHaveValue(4);
  });

  it('sends structured blocked dates and shows a blocked long-ride conflict', async () => {
    const user = userEvent.setup();
    const blockedResult = baseResult({
      status: 'blocked',
      conflicts: [{
        conflict_id: 'conflict-long',
        kind: 'hard_constraint',
        blocks_scheduling: true,
        rider_action: 'adjust_schedule',
        requires_explicit_rider_confirmation: false,
        requires_alternative_selection: false,
        reason_code: 'LONG_RIDE_DAY_BLOCKED',
        message: 'No eligible civil date remains for the long ride under hard constraints; no silent move.',
        planned_session_key: 'long-session',
      }],
    });
    const { requests } = mockSchedulingApi(() => apiResponse(blockedResult));

    await goToBasics(user);
    await user.clear(screen.getByLabelText(/max sessions per week/i));
    await user.type(screen.getByLabelText(/max sessions per week/i), '5');
    await user.click(screen.getByRole('button', { name: /add blocked date range/i }));
    await user.type(screen.getByLabelText(/blocked start date 1/i), '2027-01-09');
    await user.type(screen.getByLabelText(/blocked end date 1/i), '2027-01-09');
    await confirmOnboardingAndOpenCalendar(user);

    expect(await screen.findByText(/LONG_RIDE_DAY_BLOCKED/i)).toBeInTheDocument();
    expect(screen.getByText(/no eligible civil date remains for the long ride/i)).toBeInTheDocument();
    expect(requests[0].body.planning_request.hard_constraints.blocked_dates).toEqual([
      { start_date: '2027-01-09', end_date: '2027-01-09' },
    ]);
    expect(screen.queryAllByTestId(/^candidate-card-/)).toHaveLength(0);
  });

  it('validates invalid plan start and blocked date ordering on the basics step', async () => {
    const user = userEvent.setup();
    mockSchedulingApi(() => apiResponse(baseResult()));
    await goToBasics(user);

    expect(screen.getByLabelText(/plan start date/i)).toHaveValue('2027-01-04');
    expect(screen.queryByLabelText(/iana time zone/i)).not.toBeInTheDocument();

    await user.clear(screen.getByLabelText(/plan start date/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/plan start date/i);

    await user.type(screen.getByLabelText(/plan start date/i), '2027-01-04');
    await user.click(screen.getByRole('button', { name: /add blocked date range/i }));
    await user.type(screen.getByLabelText(/blocked start date 1/i), '2027-02-19');
    await user.type(screen.getByLabelText(/blocked end date 1/i), '2027-02-15');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/blocked date/i);

    await user.clear(screen.getByLabelText(/blocked start date 1/i));
    await user.type(screen.getByLabelText(/blocked start date 1/i), '2027-02-15');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /effort/i })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
  });

  it('sends checked daily hours, zero for unchecked days, and structured experience to the API', async () => {
    const user = userEvent.setup();
    const { requests } = mockSchedulingApi(() => apiResponse(baseResult()));
    render(<OnboardingFlow />);
    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/monday hours/i));
    await user.type(screen.getByLabelText(/monday hours/i), '1.5');
    await user.click(screen.getByRole('checkbox', { name: /wednesday available/i }));
    await user.selectOptions(
      screen.getByLabelText(/structured training experience/i),
      'New to structured training',
    );
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
    await user.click(screen.getByRole('button', { name: /open scheduling calendar/i }));
    expect(await screen.findByRole('heading', { name: /scheduling calendar/i })).toBeInTheDocument();

    expect(requests[0].body.planning_request).toMatchObject({
      contract_version: '0.4.0',
      structured_experience: 'New to structured training',
      soft_preferences: {
        weekday_targets: { mon: 90, tue: 0, wed: 0, thu: 0, fri: 0, sat: 120, sun: 60 },
      },
    });
    expect(requests[0].body.planning_request.time_zone).toBeUndefined();
    await screen.findByText(/structured training experience/i);
  });

  it('shows pending outside-target confirmation and lets the rider decline it', async () => {
    const user = userEvent.setup();
    const sessionA = 'session-a';
    const sessionB = 'session-b';
    const initial = baseResult({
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
        alternative('alt-a-mon', sessionA, '2027-01-04', 'mon'),
        alternative('alt-a-tue', sessionA, '2027-01-05', 'tue', true),
        alternative('alt-b-wed', sessionB, '2027-01-06', 'wed'),
        alternative('alt-b-thu', sessionB, '2027-01-07', 'thu', true),
      ],
    });
    const outsideConflict = {
      conflict_id: 'conflict-outside-a',
      kind: 'outside_weekday_target',
      blocks_scheduling: false,
      rider_action: 'explicit_confirmation',
      requires_explicit_rider_confirmation: true,
      requires_alternative_selection: false,
      reason_code: 'NO_WEEKDAY_TARGET',
      message: 'Planned 45-minute session is outside the weekday availability target (0 means unavailable); explicit rider confirmation required.',
      planned_session_key: sessionA,
      date: '2027-01-05',
      weekday: 'tue',
      alternative_id: 'alt-a-tue',
    };
    const pendingResult = baseResult({
      conflicts: [initial.conflicts[0], initial.conflicts[1], outsideConflict],
      confirmations: [
        {
          confirmation_id: 'confirmation-a',
          conflict_id: 'conflict-select-a',
          status: 'confirmed',
          explicit_rider_confirmation: true,
          confirmed_at: '2026-12-27T10:00:00Z',
          selected_alternative_id: 'alt-a-tue',
        },
        initial.confirmations[1],
        { confirmation_id: 'confirmation-outside-a', conflict_id: 'conflict-outside-a', status: 'pending', explicit_rider_confirmation: false },
      ],
      placement_alternatives: initial.placement_alternatives,
    });
    const declinedResult = baseResult({
      conflicts: pendingResult.conflicts,
      confirmations: [
        pendingResult.confirmations[0],
        pendingResult.confirmations[1],
        { confirmation_id: 'confirmation-outside-a', conflict_id: 'conflict-outside-a', status: 'declined', explicit_rider_confirmation: false },
      ],
      placement_alternatives: initial.placement_alternatives,
    });
    const { requests } = mockSchedulingApi((body) => {
      const count = body.rider_decisions.confirmations.length;
      if (count === 0) return apiResponse(initial);
      const selection = body.rider_decisions.confirmations.find((item) => item.conflict_id === 'conflict-select-a');
      if (selection?.selected_alternative_id === 'alt-a-tue' && count === 1) return apiResponse(pendingResult);
      return apiResponse(declinedResult);
    });

    await goToBasics(user);
    await user.clear(screen.getByLabelText(/max sessions per week/i));
    await user.type(screen.getByLabelText(/max sessions per week/i), '5');
    await confirmOnboardingAndOpenCalendar(user);

    await screen.findAllByTestId(/^candidate-card-/);
    await user.click(screen.getByRole('button', { name: /choose option 2027-01-05/i }));
    const pendingCard = await screen.findByTestId('candidate-card-alt-a-tue');
    expect(within(pendingCard).getByText('selected')).toBeInTheDocument();
    expect(await within(pendingCard).findByText('pending')).toBeInTheDocument();
    expect(screen.getByTestId('conflict-conflict-outside-a')).toHaveTextContent(/outside the weekday availability target/i);

    const confirmButton = screen.getByRole('button', { name: /confirm outside-target session on 2027-01-05/i });
    expect(confirmButton).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /decline confirmation on 2027-01-05/i }));
    const declinedCard = await screen.findByTestId('candidate-card-alt-a-tue');
    expect(await within(declinedCard).findByText('declined')).toBeInTheDocument();
    expect(requests.length).toBe(3);
    const declineDecision = requests[2].body.rider_decisions.confirmations.find(
      (item) => item.conflict_id === 'conflict-outside-a',
    );
    expect(declineDecision).toEqual({
      conflict_id: 'conflict-outside-a',
      status: 'declined',
      explicit_rider_confirmation: false,
    });
  });
});
