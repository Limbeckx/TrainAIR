import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { OnboardingFlow } from './OnboardingFlow';

describe('OnboardingFlow', () => {
  beforeEach(() => {
    window.localStorage.clear();
    vi.stubGlobal('fetch', vi.fn(async (url, options) => {
      const body = options?.body ? JSON.parse(options.body) : {};
      if (url === '/api/onboarding') {
        return {
          ok: true,
          json: async () => ({
            submission_id: 'api-submission-1234',
            rider_id: body.rider_id,
            confirmed_at: '2027-01-01T10:00:00Z',
            submission_status: 'confirmed',
          }),
        };
      }
      return { ok: true, json: async () => ({ plans: [] }) };
    }));
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  async function goToGoal(user) {
    render(<OnboardingFlow />);
    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
  }

  async function goToRiding(user) {
    await goToGoal(user);
    await user.click(screen.getByRole('button', { name: /continue/i }));
  }

  async function goToEffort(user) {
    await goToRiding(user);
    await user.click(screen.getByRole('button', { name: /continue/i }));
  }

  it('prefills synthetic imported profile data and requires adult confirmation', async () => {
    const user = userEvent.setup();
    render(<OnboardingFlow />);

    expect(screen.getByRole('heading', { name: /profile/i })).toBeInTheDocument();
    expect(screen.getByText(/imported synthetic sample/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/display name/i)).toHaveValue('Sam Example');
    expect(screen.getByLabelText(/email/i)).toHaveValue('sam.example@example.test');

    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/18 or older/i);

    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.clear(screen.getByLabelText(/display name/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/display name/i);
    await user.type(screen.getByLabelText(/display name/i), 'Sam Example');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /choose your goal/i })).toBeInTheDocument();
  });

  it('offers the four contract goals, hides duration for events, and validates event details', async () => {
    const user = userEvent.setup();
    render(<OnboardingFlow />);
    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    const goals = screen.getAllByRole('radio', { name: /goal:/i });
    expect(goals.map((goal) => goal.value)).toEqual(['event', 'raise_ftp', 'get_fit', 'ride_farther']);
    expect(screen.queryByText(/get faster/i)).not.toBeInTheDocument();
    expect(screen.getAllByRole('radio', { name: /weeks$/i }).map((radio) => radio.value)).toEqual(['8', '12']);

    await user.click(screen.getByRole('radio', { name: /goal: Event/i }));
    expect(screen.queryByRole('group', { name: /plan duration/i })).not.toBeInTheDocument();
    expect(screen.getByRole('group', { name: /event details/i })).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/event date/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/event date/i);

    await user.type(screen.getByLabelText(/event date/i), '2027-06-15');
    await user.clear(screen.getByLabelText(/distance/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/distance/i);

    await user.type(screen.getByLabelText(/distance/i), '100');
    await user.type(screen.getByLabelText(/elevation/i), '1200');
    await user.click(screen.getByRole('button', { name: /continue/i }));

    expect(screen.getByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/monday hours/i)).toHaveValue(1);
    expect(screen.getByText(/calculated weekly total/i)).toHaveTextContent('5 hours');
  });

  it('prefills daily availability and structured experience, validates hours, and reaches effort', async () => {
    const user = userEvent.setup();
    await goToRiding(user);

    expect(screen.getByRole('checkbox', { name: /monday available/i })).toBeChecked();
    expect(screen.getByRole('checkbox', { name: /tuesday available/i })).not.toBeChecked();
    expect(screen.getByLabelText(/monday hours/i)).toHaveValue(1);
    expect(screen.getByLabelText(/saturday hours/i)).toHaveValue(2);
    expect(screen.getByText(/calculated weekly total/i)).toHaveTextContent('5 hours');
    expect(screen.getByLabelText(/rides per week/i)).toHaveValue(3);
    expect(screen.getByLabelText(/longest recent ride/i)).toHaveValue(60);
    const experience = screen.getByLabelText(/structured training experience/i);
    expect(experience.tagName).toBe('SELECT');
    expect([...experience.options].map((option) => option.value)).toEqual([
      'New to structured training',
      'Some structured rides',
      'Experienced with structured training',
    ]);
    expect(experience).toHaveValue('Some structured rides');
    expect(screen.getByLabelText(/preferred long-ride day/i)).toHaveValue('sat');
    expect(screen.getByLabelText(/plan start date/i)).toHaveValue('2027-01-04');
    expect(screen.getByRole('option', { name: /tuesday \(unavailable\)/i })).toBeDisabled();
    expect(screen.getByRole('option', { name: /saturday/i })).toBeEnabled();
    expect(screen.getByLabelText(/max sessions/i)).toHaveValue(4);
    expect(screen.getByLabelText(/indoor or outdoor preference/i)).toHaveValue('outdoor');
    expect(screen.queryByLabelText(/iana time zone/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: /availability/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/weekly hours/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/recent break/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/other training/i)).not.toBeInTheDocument();
    expect(screen.getByText(/step 3 of 5/i)).toBeInTheDocument();

    await user.clear(screen.getByLabelText(/monday hours/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/positive hours/i);

    await user.type(screen.getByLabelText(/monday hours/i), '0');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/positive hours/i);

    await user.clear(screen.getByLabelText(/monday hours/i));
    await user.type(screen.getByLabelText(/monday hours/i), '1.333');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/positive hours/i);

    await user.clear(screen.getByLabelText(/monday hours/i));
    await user.type(screen.getByLabelText(/monday hours/i), '1.5');
    expect(screen.getByText(/calculated weekly total/i)).toHaveTextContent('5.5 hours');
    await user.click(screen.getByRole('checkbox', { name: /wednesday available/i }));
    expect(screen.getByText(/calculated weekly total/i)).toHaveTextContent('4.5 hours');

    await user.clear(screen.getByLabelText(/rides per week/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/rides per week/i);

    await user.type(screen.getByLabelText(/rides per week/i), '4');
    await user.clear(screen.getByLabelText(/longest recent ride/i));
    await user.type(screen.getByLabelText(/longest recent ride/i), '-5');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/longest recent ride/i);

    await user.clear(screen.getByLabelText(/longest recent ride/i));
    await user.type(screen.getByLabelText(/longest recent ride/i), '70');
    await user.selectOptions(screen.getByLabelText(/structured training experience/i), 'Experienced with structured training');
    await user.click(screen.getByRole('button', { name: /continue/i }));

    expect(screen.getByRole('heading', { name: /effort/i })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: /power meter/i })).toBeChecked();
    expect(screen.getByLabelText(/ftp watts/i)).toHaveValue(250);
  });

  it('prefills equipment, requires FTP provenance when FTP is entered, and allows unknown FTP', async () => {
    const user = userEvent.setup();
    await goToEffort(user);

    expect(screen.getByLabelText(/indoor trainer/i)).toBeChecked();
    expect(screen.getByLabelText(/ftp source/i)).toHaveValue('Synthetic field test');
    expect(screen.getByLabelText(/ftp method/i)).toHaveValue('20-minute test');
    expect(screen.getByLabelText(/ftp date/i)).toHaveValue('2026-12-20');
    expect(screen.getByLabelText(/heart rate/i)).toHaveValue(165);
    expect(screen.getByLabelText(/weight/i)).toHaveValue(75);
    expect(screen.getByLabelText(/terrain/i)).toHaveValue('Road');

    await user.clear(screen.getByLabelText(/ftp source/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/ftp source/i);

    await user.type(screen.getByLabelText(/ftp source/i), 'Synthetic test');
    await user.clear(screen.getByLabelText(/ftp method/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/ftp method/i);

    await user.type(screen.getByLabelText(/ftp method/i), 'Synthetic protocol');
    await user.clear(screen.getByLabelText(/ftp date/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/ftp date/i);

    await user.type(screen.getByLabelText(/ftp date/i), '2026-12-21');
    await user.clear(screen.getByLabelText(/ftp watts/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
    expect(screen.getByText('2027-01-04')).toBeInTheDocument();
    expect(screen.getAllByText('Saturday')).toHaveLength(2);
  });

  it('removes the Availability screen and validates scheduling basics on the basics step', async () => {
    const user = userEvent.setup();
    await goToRiding(user);

    expect(screen.getByLabelText(/preferred long-ride day/i)).toHaveValue('sat');
    expect(screen.getByLabelText(/plan start date/i)).toHaveValue('2027-01-04');
    expect(screen.getByLabelText(/max sessions/i)).toHaveValue(4);
    expect(screen.getByLabelText(/indoor or outdoor preference/i)).toHaveValue('outdoor');
    expect(screen.queryByLabelText(/iana time zone/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/minutes\)/i)).not.toBeInTheDocument();

    await user.clear(screen.getByLabelText(/max sessions/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/max sessions/i);

    await user.type(screen.getByLabelText(/max sessions/i), '4');
    await user.click(screen.getByRole('checkbox', { name: /saturday available/i }));
    expect(screen.getByText(/choose an available day with positive hours/i)).toBeInTheDocument();
    expect(screen.getByRole('option', { name: /saturday \(unavailable\)/i })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/long-ride day/i);

    await user.selectOptions(screen.getByLabelText(/preferred long-ride day/i), 'sun');
    expect(screen.queryByText(/choose an available day with positive hours/i)).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('heading', { name: /effort/i })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /continue/i }));

    expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: /availability/i })).not.toBeInTheDocument();
    expect(screen.getByText(/getting the basics in/i)).toBeInTheDocument();
    expect(screen.getByText(/raise ftp/i)).toBeInTheDocument();
    expect(screen.getByText(/8 weeks/i)).toBeInTheDocument();
  });

  it('shows a review, requires explicit confirmation, and emits a contract-shaped submission', async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(<OnboardingFlow onConfirm={onConfirm} />);

    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.clear(screen.getByLabelText(/display name/i));
    await user.type(screen.getByLabelText(/display name/i), 'Sam Example Two');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    await user.clear(screen.getByLabelText(/monday hours/i));
    await user.type(screen.getByLabelText(/monday hours/i), '1.5');
    await user.click(screen.getByRole('checkbox', { name: /wednesday available/i }));
    await user.selectOptions(
      screen.getByLabelText(/structured training experience/i),
      'Experienced with structured training',
    );
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    expect(screen.getByRole('heading', { name: /review/i })).toBeInTheDocument();
    expect(screen.getByText(/safety screening is not implemented/i)).toBeInTheDocument();
    expect(screen.getByText(/cleared imported values are listed/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/confirm/i);
    expect(onConfirm).not.toHaveBeenCalled();

    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));

    expect(await screen.findByRole('heading', { name: /onboarding complete/i })).toBeInTheDocument();
    expect(onConfirm).toHaveBeenCalledTimes(1);
    const submission = onConfirm.mock.calls[0][0];
    expect(submission).toMatchObject({
      rider_id: '11111111-1111-4111-8111-111111111111',
      submission_id: 'api-submission-1234',
      import_sources: [
        { source: 'synthetic_demo_import', imported_at: '2026-12-26T10:05:00Z' },
      ],
      submission_status: 'confirmed',
      confirmed_at: '2027-01-01T10:00:00Z',
    });
    expect(submission.imported_values.display_name).toBe('Sam Example');
    expect(submission.imported_values).not.toHaveProperty('weekly_hours');
    expect(submission.imported_values).not.toHaveProperty('recent_break');
    expect(submission.imported_values).not.toHaveProperty('other_training');
    expect(submission.imported_values.structured_experience).toBe('Some structured rides');
    expect(submission.rider_corrections).toMatchObject({
      adult_confirmed: true,
      display_name: 'Sam Example Two',
      structured_experience: 'Experienced with structured training',
      availability_minutes: {
        mon: 90,
        tue: 0,
        wed: 0,
        thu: 0,
        fri: 0,
        sat: 120,
        sun: 60,
      },
    });
    expect(submission.rider_corrections).not.toHaveProperty('rides_per_week');
    expect(submission.rider_corrections).not.toHaveProperty('weekly_hours');
    expect(submission.rider_corrections).not.toHaveProperty('recent_break');
    expect(submission.rider_corrections).not.toHaveProperty('other_training');
  });

  it('represents cleared imported fields with removed_fields instead of invented values', async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(<OnboardingFlow onConfirm={onConfirm} />);

    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    await user.clear(screen.getByLabelText(/ftp watts/i));
    await user.clear(screen.getByLabelText(/heart rate/i));
    await user.clear(screen.getByLabelText(/weight/i));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
    expect(await screen.findByRole('heading', { name: /onboarding complete/i })).toBeInTheDocument();

    const submission = onConfirm.mock.calls[0][0];
    expect(submission.imported_values).toMatchObject({
      ftp_watts: 250,
      ftp_source: 'Synthetic field test',
      ftp_method: '20-minute test',
      ftp_date: '2026-12-20',
      heart_rate_bpm: 165,
      weight_kilograms: 75,
    });
    expect(submission.rider_corrections).not.toHaveProperty('ftp_unknown');
    expect(submission.rider_corrections).not.toHaveProperty('ftp_watts');
    expect(submission.rider_corrections).not.toHaveProperty('heart_rate_bpm');
    expect(submission.rider_corrections).not.toHaveProperty('weight_kilograms');
    expect(submission.rider_corrections.removed_fields).toEqual(expect.arrayContaining([
      'ftp_watts',
      'ftp_source',
      'ftp_method',
      'ftp_date',
      'heart_rate_bpm',
      'weight_kilograms',
    ]));
  });

  it('emits event fields and removes imported duration_weeks for an event goal', async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(<OnboardingFlow onConfirm={onConfirm} />);

    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('radio', { name: /goal: Event/i }));
    await user.type(screen.getByLabelText(/event date/i), '2027-06-15');
    await user.type(screen.getByLabelText(/distance/i), '100');
    await user.type(screen.getByLabelText(/elevation/i), '1200');
    await user.type(screen.getByLabelText(/ambition/i), 'Finish strong');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
    expect(await screen.findByRole('heading', { name: /onboarding complete/i })).toBeInTheDocument();

    const submission = onConfirm.mock.calls[0][0];
    expect(submission.imported_values).not.toHaveProperty('event_date');
    expect(submission.imported_values.duration_weeks).toBe(8);
    expect(submission.rider_corrections).toMatchObject({
      goal_type: 'event',
      event_date: '2027-06-15',
      event_distance_kilometers: 100,
      event_elevation_meters: 1200,
      event_ambition: 'Finish strong',
    });
    expect(submission.rider_corrections).not.toHaveProperty('duration_weeks');
    expect(submission.rider_corrections.removed_fields).toContain('duration_weeks');
  });

  it('does not leak hidden event fields into a non-event submission after goal switching', async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(<OnboardingFlow onConfirm={onConfirm} />);

    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('radio', { name: /goal: Event/i }));
    await user.type(screen.getByLabelText(/event date/i), '2027-06-15');
    await user.type(screen.getByLabelText(/distance/i), '100');
    await user.type(screen.getByLabelText(/elevation/i), '1200');
    await user.click(screen.getByRole('radio', { name: /goal: Raise FTP/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
    expect(await screen.findByRole('heading', { name: /onboarding complete/i })).toBeInTheDocument();

    const submission = onConfirm.mock.calls[0][0];
    expect(submission.rider_corrections).not.toHaveProperty('event_date');
    expect(submission.rider_corrections).not.toHaveProperty('event_distance_kilometers');
    expect(submission.rider_corrections).not.toHaveProperty('event_elevation_meters');
    expect(submission.rider_corrections).not.toHaveProperty('duration_weeks');
    expect(submission.rider_corrections).not.toHaveProperty('removed_fields');
  });

  it('resets confirmation when the rider goes back and edits details', async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    render(<OnboardingFlow onConfirm={onConfirm} />);

    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    const confirmation = screen.getByRole('checkbox', { name: /i confirm these onboarding details/i });
    await user.click(confirmation);
    expect(confirmation).toBeChecked();
    await user.click(screen.getByRole('button', { name: /back/i }));
    await user.click(screen.getByRole('button', { name: /back/i }));
    expect(screen.getByRole('heading', { name: /getting the basics in/i })).toBeInTheDocument();
    await user.clear(screen.getByLabelText(/max sessions/i));
    await user.type(screen.getByLabelText(/max sessions/i), '5');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    expect(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i })).not.toBeChecked();
    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/confirm/i);
    expect(onConfirm).not.toHaveBeenCalled();

    await user.click(screen.getByRole('checkbox', { name: /i confirm these onboarding details/i }));
    await user.click(screen.getByRole('button', { name: /confirm onboarding/i }));
    expect(await screen.findByRole('heading', { name: /onboarding complete/i })).toBeInTheDocument();
    expect(onConfirm.mock.calls[0][0].rider_corrections.max_sessions_per_week).toBe(5);
  });

  it('rejects fractional heart rate and daily availability hours that are not whole minutes', async () => {
    const user = userEvent.setup();
    render(<OnboardingFlow />);

    await user.click(screen.getByRole('checkbox', { name: /18 or older/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));
    await user.click(screen.getByRole('button', { name: /continue/i }));

    await user.clear(screen.getByLabelText(/monday hours/i));
    await user.type(screen.getByLabelText(/monday hours/i), '1.333');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/positive hours/i);

    await user.clear(screen.getByLabelText(/monday hours/i));
    await user.type(screen.getByLabelText(/monday hours/i), '1');
    await user.click(screen.getByRole('button', { name: /continue/i }));

    await user.clear(screen.getByLabelText(/heart rate/i));
    await user.type(screen.getByLabelText(/heart rate/i), '165.5');
    await user.click(screen.getByRole('button', { name: /continue/i }));
    expect(screen.getByRole('alert')).toHaveTextContent(/heart rate/i);
  });
});
