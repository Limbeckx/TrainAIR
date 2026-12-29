import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { KarooExportReview } from './KarooExportReview';

const RIDER_ID = '11111111-1111-4111-8111-111111111111';
const SESSION = {
  session_id: 'generated-session-session-a',
  workout_id: 'generated-workout-session-a',
  session_key: 'session-a',
  scheduled_date: '2027-01-04',
  duration_minutes: 45,
  environment: 'outdoor',
  purpose: 'Endurance draft session-a',
  session_intent: 'endurance',
};
const WORKOUT = {
  workout_id: 'generated-workout-session-a',
  name: 'Synthetic draft session-a',
  steps: [{
    order: 1,
    step_type: 'synthetic_steady',
    duration_seconds: 2700,
    target: { power_ftp_fraction: 0.655 },
  }],
};

function makePreview(overrides = {}) {
  const karooWorkout = {
    name: 'Synthetic draft session-a [draft/test-only]',
    description: 'TrainAIR draft/test-only (synthetic, non-actionable). p=plan-1 v=1 g=gen-1 s=session-a w=generated-workout-session-a',
    author: 'TrainAIR local prototype',
    steps: [{ type: 'steady', duration_seconds: 2700, power: 0.655 }],
  };
  return {
    preview: {
      plan_id: 'plan-1',
      plan_version_id: 'version-1',
      plan_version_number: 1,
      generation_id: 'gen-1',
      generation_input_hash: 'sha256:' + 'c'.repeat(64),
      rider_id: RIDER_ID,
      session_key: 'session-a',
      session_id: SESSION.session_id,
      workout_id: WORKOUT.workout_id,
      planned_date: '2027-01-04',
      source_workout_name: WORKOUT.name,
      workout_name: karooWorkout.name,
      workout_description: karooWorkout.description,
      workout_author: karooWorkout.author,
      source_steps: WORKOUT.steps,
      converted_steps: karooWorkout.steps,
      karoo_workout: karooWorkout,
      karoo_create_arguments: {
        workout: karooWorkout,
        planned_date: '2027-01-04',
        confirm: true,
      },
      provenance: { draft: true, synthetic: true, test_only: true },
      source_hash: 'hash123',
    },
    last_known_export: null,
    ...overrides,
  };
}

function makeExport(overrides = {}) {
  const exportRecord = {
    export_id: 'export-1',
    plan_id: 'plan-1',
    version_id: 'version-1',
    version_number: 1,
    generation_id: 'gen-1',
    rider_id: RIDER_ID,
    session_key: 'session-a',
    session_id: SESSION.session_id,
    workout_id: WORKOUT.workout_id,
    source_hash: 'hash123',
    reviewed_payload: { name: 'Synthetic draft session-a [draft/test-only]', steps: [{ type: 'steady', duration_seconds: 2700, power: 0.655 }] },
    planned_date: '2027-01-04',
    provenance: { draft: true, synthetic: true, test_only: true },
    status: 'staged',
    confirmed_at: '2027-01-02T11:00:00.000Z',
    confirmed_revision: 2,
    hammerhead_workout_id: 'hh-workout-123',
    receipt: { id: 'hh-workout-123' },
    error_code: null,
    error_message: null,
    created_at: '2027-01-02T11:00:00.000Z',
    updated_at: '2027-01-02T11:00:00.000Z',
    last_known_state: true,
    synchronized: false,
    matches_current_source: true,
    attempt_number: 1,
    retry_of_export_id: null,
    ...overrides,
  };
  return {
    plan: { plan_id: 'plan-1', revision: 3, current_version_number: 1, current_version_id: 'version-1' },
    current_version: { version_id: 'version-1', version_number: 1, scheduling_result: { input_hash: 'sha256:' + 'a'.repeat(64) } },
    latest_generation: null,
    karoo_exports: [],
    export: exportRecord,
    idempotent_replay: false,
  };
}

function installFetch({ auth = { configured: true, authorized: true, expires_at: null }, preview = makePreview(), exportResponse = makeExport(), retryResponse = makeExport({ export_id: 'export-2', attempt_number: 2, retry_of_export_id: 'export-1', hammerhead_workout_id: 'hh-retry-456', receipt: { id: 'hh-retry-456' } }), previewReject = null, exportReject = null, exportError = null, retryReject = null, retryError = null, authUrl = { configured: true, authorization_url: 'https://api.hammerhead.io/v1/auth/oauth/authorize?state=x', redirect_uri: 'http://127.0.0.1:3001/oauth/callback' } } = {}) {
  const fetchMock = vi.fn(async (url, options = {}) => {
    const method = options.method || 'GET';
    if (url === '/api/karoo/auth-status') return { ok: true, json: async () => auth };
    if (url === '/api/karoo/authorization-url') return { ok: true, json: async () => authUrl };
    if (url.endsWith('/karoo-export-preview') && method === 'GET') {
      if (previewReject) throw previewReject;
      return { ok: true, json: async () => preview };
    }
    if (url.endsWith('/karoo-export-retry') && method === 'POST') {
      if (retryReject) throw retryReject;
      if (retryError) {
        return {
          ok: false,
          status: retryError.status,
          json: async () => retryError.body,
        };
      }
      return { ok: true, json: async () => retryResponse };
    }
    if (url.endsWith('/karoo-export') && method === 'POST') {
      if (exportReject) throw exportReject;
      if (exportError) {
        return {
          ok: false,
          status: exportError.status,
          json: async () => exportError.body,
        };
      }
      return { ok: true, json: async () => exportResponse };
    }
    return { ok: false, status: 404, json: async () => ({ error: 'not_found' }) };
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderReview(props = {}) {
  return render(
    <KarooExportReview
      planId="plan-1"
      versionNumber={1}
      expectedRevision={2}
      session={SESSION}
      workout={WORKOUT}
      onClose={vi.fn()}
      onExported={vi.fn()}
      {...props}
    />,
  );
}

async function waitReady() {
  await screen.findByText(/Ready — review the exact workout and confirm/i);
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('Karoo export review UI', () => {
  it('shows exact workout content, provenance, authorization, explicit confirmation and staged wording', async () => {
    const fetchMock = installFetch();
    const user = userEvent.setup();
    const onExported = vi.fn();
    renderReview({ onExported });
    expect(await screen.findByTestId('karoo-export-status')).toBeInTheDocument();
    await waitReady();

    const review = screen.getByTestId('karoo-export-review');
    expect(within(review).getByText(/Generated draft \/ test-only workout — synthetic and non-actionable/i)).toBeInTheDocument();
    expect(within(review).getAllByText('Synthetic draft session-a [draft/test-only]').length).toBeGreaterThan(0);
    expect(within(review).getByText(/Planned date:/).parentElement).toHaveTextContent('2027-01-04');
    expect(within(review).getByText(/power_ftp_fraction = 0.655 FTP fraction/i)).toBeInTheDocument();
    expect(within(review).getByText(/type: steady · duration_seconds: 2700 · power: 0.655/i)).toBeInTheDocument();
    expect(screen.getByTestId('karoo-payload')).toHaveTextContent('"confirm": true');
    expect(screen.getByTestId('karoo-auth-state')).toHaveTextContent(/Authorized/i);

    const sendButton = screen.getByRole('button', { name: /Confirm and send to Karoo/i });
    expect(sendButton).toBeDisabled();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm sending this one workout to Karoo/i }));
    expect(sendButton).toBeEnabled();
    await user.click(sendButton);

    expect(await screen.findByTestId('karoo-staged-success')).toHaveTextContent(
      'Staged on Karoo. Open Workouts on your Karoo and start it when ready.',
    );
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(
      'Staged on Karoo. Open Workouts on your Karoo and start it when ready.',
    );
    expect(screen.queryByText(/ride started/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/synchronized/i)).not.toBeInTheDocument();
    const exportCall = fetchMock.mock.calls.find(([url, options]) => url.endsWith('/karoo-export') && options?.method === 'POST');
    expect(exportCall).toBeTruthy();
    expect(JSON.parse(exportCall[1].body)).toEqual({
      expected_revision: 2,
      source_hash: 'hash123',
      confirm: true,
    });
    expect(onExported).toHaveBeenCalledTimes(1);
  });

  it('shows unauthorized state, loads the authorization link, and prevents confirmation', async () => {
    installFetch({ auth: { configured: true, authorized: false, expires_at: null } });
    const user = userEvent.setup();
    renderReview();
    await waitReady();
    expect(screen.getByTestId('karoo-auth-state')).toHaveTextContent(/Not authorized/i);
    expect(screen.getByRole('checkbox', { name: /explicitly confirm/i })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: /Get authorization link/i }));
    const link = await screen.findByRole('link', { name: /Open Karoo authorization/i });
    expect(link).toHaveAttribute('href', 'https://api.hammerhead.io/v1/auth/oauth/authorize?state=x');
    expect(document.body.textContent).not.toMatch(/Bearer\s+[A-Za-z0-9]/);
  });

  it('shows last-known export state without claiming synchronization and blocks resend', async () => {
    const lastKnown = {
      ...makeExport().export,
      last_known_state: true,
      synchronized: false,
      matches_current_source: true,
    };
    installFetch({ preview: makePreview({ last_known_export: lastKnown }) });
    renderReview();
    await waitReady();
    const lastKnownSection = screen.getByTestId('karoo-last-known');
    expect(lastKnownSection).toHaveTextContent('Last known export state');
    expect(lastKnownSection).toHaveTextContent('not a live synchronization check');
    expect(lastKnownSection).toHaveTextContent('Staged on Karoo — last known export state');
    expect(lastKnownSection).toHaveTextContent('hh-workout-123');
    expect(screen.queryByRole('button', { name: /Confirm and send to Karoo/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Confirm retry and send to Karoo/i })).not.toBeInTheDocument();
    expect(screen.getByText(/No second remote create will be sent/i)).toBeInTheDocument();
  });

  it('shows unknown outcome guidance for a timeout/ambiguous response without auto retry', async () => {
    const fetchMock = installFetch({
      exportResponse: makeExport({
        status: 'unknown',
        hammerhead_workout_id: null,
        receipt: null,
        error_code: 'KAROO_TIMEOUT',
        error_message: 'Outcome unknown. KarooMCP timed out; check Hammerhead before retrying. No automatic retry was attempted.',
      }),
    });
    const user = userEvent.setup();
    const onExported = vi.fn();
    renderReview({ onExported });
    await waitReady();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm/i }));
    await user.click(screen.getByRole('button', { name: /Confirm and send to Karoo/i }));
    expect(await screen.findByTestId('karoo-export-status')).toHaveTextContent(/Outcome unknown/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/check Hammerhead\/Karoo before manual reconciliation/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/No automatic retry was attempted/i);
    expect(screen.getByTestId('karoo-export-review')).toHaveAttribute('data-state', 'unknown');
    const exportCalls = fetchMock.mock.calls.filter(([url, options]) => url.endsWith('/karoo-export') && options?.method === 'POST');
    expect(exportCalls).toHaveLength(1);
    expect(onExported).toHaveBeenCalledTimes(1);
  });

  it('shows a safe failed state for a provider failure without claiming staging', async () => {
    installFetch({
      exportResponse: makeExport({
        status: 'failed',
        hammerhead_workout_id: null,
        receipt: null,
        error_code: 'KAROO_PROVIDER_ERROR',
        error_message: 'KarooMCP reported that the workout could not be staged.',
      }),
    });
    const user = userEvent.setup();
    renderReview();
    await waitReady();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm/i }));
    await user.click(screen.getByRole('button', { name: /Confirm and send to Karoo/i }));
    expect(await screen.findByTestId('karoo-export-status')).toHaveTextContent(/Export failed/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/could not be staged/i);
    expect(screen.queryByTestId('karoo-staged-success')).not.toBeInTheDocument();
    expect(screen.getByTestId('karoo-export-review')).toHaveAttribute('data-state', 'failed');
    // A newly failed export offers only the dedicated retry path with a fresh confirmation.
    expect(screen.getByTestId('karoo-retry-warning')).toHaveTextContent(/previous attempts and receipts/i);
    expect(screen.getByRole('checkbox', { name: /explicitly confirm retrying this one workout/i })).not.toBeChecked();
    expect(screen.getByRole('button', { name: /Confirm retry and send to Karoo/i })).toBeDisabled();
  });

  it('retries a definitively failed export only after new explicit confirmation and keeps attempt identity', async () => {
    const failedRecord = makeExport().export;
    Object.assign(failedRecord, {
      status: 'failed',
      hammerhead_workout_id: null,
      receipt: null,
      error_code: 'KAROO_PROVIDER_ERROR',
      error_message: 'KarooMCP reported that the workout could not be staged.',
      attempt_number: 1,
      retry_of_export_id: null,
    });
    const fetchMock = installFetch({
      preview: makePreview({ last_known_export: failedRecord }),
    });
    const onExported = vi.fn();
    const user = userEvent.setup();
    renderReview({ expectedRevision: 3, onExported });
    await waitReady();
    const lastKnownSection = screen.getByTestId('karoo-last-known');
    expect(lastKnownSection).toHaveTextContent('Failed — last known export state');
    expect(lastKnownSection).toHaveTextContent('Attempt 1');
    expect(screen.getByTestId('karoo-retry-warning')).toHaveTextContent(/requires a new confirmation/i);
    expect(screen.queryByRole('checkbox', { name: /explicitly confirm sending/i })).not.toBeInTheDocument();
    const retryButton = screen.getByRole('button', { name: /Confirm retry and send to Karoo/i });
    expect(retryButton).toBeDisabled();
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith('/karoo-export-retry'))).toHaveLength(0);
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm retrying this one workout/i }));
    expect(retryButton).toBeEnabled();
    await user.click(retryButton);
    expect(await screen.findByTestId('karoo-staged-success')).toHaveTextContent(
      'Staged on Karoo. Open Workouts on your Karoo and start it when ready.',
    );
    const retryCalls = fetchMock.mock.calls.filter(
      ([url, options]) => url.endsWith('/karoo-export-retry') && options?.method === 'POST',
    );
    expect(retryCalls).toHaveLength(1);
    expect(JSON.parse(retryCalls[0][1].body)).toEqual({
      expected_revision: 3,
      source_hash: 'hash123',
      confirm: true,
      failed_export_id: 'export-1',
    });
    expect(fetchMock.mock.calls.filter(
      ([url, options]) => url.endsWith('/karoo-export') && options?.method === 'POST',
    )).toHaveLength(0);
    expect(onExported).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('karoo-last-known')).toHaveTextContent('Staged on Karoo — last known export state');
    expect(screen.getByTestId('karoo-last-known')).toHaveTextContent('Attempt 2 · explicit retry of export-1');
  });

  it('requires a fresh confirmation for each failed retry and targets the new failed attempt', async () => {
    const failedRecord = makeExport().export;
    Object.assign(failedRecord, {
      status: 'failed',
      hammerhead_workout_id: null,
      receipt: null,
      error_code: 'KAROO_PROVIDER_ERROR',
      error_message: 'KarooMCP reported that the workout could not be staged.',
      attempt_number: 1,
      retry_of_export_id: null,
    });
    const retryFailed = makeExport({
      export_id: 'export-2',
      attempt_number: 2,
      retry_of_export_id: 'export-1',
      status: 'failed',
      hammerhead_workout_id: null,
      receipt: null,
      error_code: 'KAROO_PROVIDER_ERROR',
      error_message: 'KarooMCP reported that the retry could not be staged.',
    });
    const fetchMock = installFetch({
      preview: makePreview({ last_known_export: failedRecord }),
      retryResponse: retryFailed,
    });
    const user = userEvent.setup();
    renderReview({ expectedRevision: 3 });
    await waitReady();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm retrying this one workout/i }));
    await user.click(screen.getByRole('button', { name: /Confirm retry and send to Karoo/i }));
    expect(await screen.findByTestId('karoo-last-known')).toHaveTextContent('Attempt 2 · explicit retry of export-1');
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/Export failed/i);
    const retryCheckbox = screen.getByRole('checkbox', { name: /explicitly confirm retrying this one workout/i });
    expect(retryCheckbox).not.toBeChecked();
    expect(screen.getByRole('button', { name: /Confirm retry and send to Karoo/i })).toBeDisabled();
    await user.click(retryCheckbox);
    await user.click(screen.getByRole('button', { name: /Confirm retry and send to Karoo/i }));
    await waitFor(() => {
      expect(fetchMock.mock.calls.filter(
        ([url, options]) => url.endsWith('/karoo-export-retry') && options?.method === 'POST',
      )).toHaveLength(2);
    });
    const retryCalls = fetchMock.mock.calls.filter(
      ([url, options]) => url.endsWith('/karoo-export-retry') && options?.method === 'POST',
    );
    expect(JSON.parse(retryCalls[1][1].body)).toEqual({
      expected_revision: 3,
      source_hash: 'hash123',
      confirm: true,
      failed_export_id: 'export-2',
    });
  });

  it('shows last-known unknown outcome as not retryable and directs manual reconciliation', async () => {
    const unknownRecord = makeExport().export;
    Object.assign(unknownRecord, {
      status: 'unknown',
      hammerhead_workout_id: null,
      receipt: null,
      error_code: 'KAROO_TIMEOUT',
      error_message: 'Outcome unknown. KarooMCP timed out; check Hammerhead before retrying.',
      attempt_number: 1,
      retry_of_export_id: null,
    });
    const fetchMock = installFetch({
      preview: makePreview({ last_known_export: unknownRecord }),
    });
    renderReview();
    await waitReady();
    const lastKnownSection = screen.getByTestId('karoo-last-known');
    expect(lastKnownSection).toHaveTextContent('Unknown outcome — last known export state');
    expect(lastKnownSection).toHaveTextContent('check Hammerhead/Karoo before manual reconciliation');
    expect(lastKnownSection).toHaveTextContent('No automatic retry was attempted');
    expect(screen.queryByRole('checkbox', { name: /retrying this one workout/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Confirm retry and send to Karoo/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Confirm and send to Karoo/i })).not.toBeInTheDocument();
    expect(screen.getByTestId('karoo-no-resend')).toHaveTextContent(
      /check Hammerhead\/Karoo before manual reconciliation/i,
    );
    expect(fetchMock.mock.calls.some(([url, options]) => url.endsWith('/karoo-export-retry') && options?.method === 'POST')).toBe(false);
  });

  it('marks a retry network interruption as unknown without automatic retry', async () => {
    const failedRecord = makeExport().export;
    Object.assign(failedRecord, {
      status: 'failed',
      hammerhead_workout_id: null,
      receipt: null,
      error_code: 'KAROO_PROVIDER_ERROR',
      error_message: 'KarooMCP reported that the workout could not be staged.',
      attempt_number: 1,
      retry_of_export_id: null,
    });
    const fetchMock = installFetch({
      preview: makePreview({ last_known_export: failedRecord }),
      retryReject: new TypeError('network down'),
    });
    const onExported = vi.fn();
    const user = userEvent.setup();
    renderReview({ expectedRevision: 3, onExported });
    await waitReady();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm retrying this one workout/i }));
    await user.click(screen.getByRole('button', { name: /Confirm retry and send to Karoo/i }));
    expect(await screen.findByTestId('karoo-export-status')).toHaveTextContent(/Outcome unknown/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/check Hammerhead\/Karoo before manual reconciliation/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/No automatic retry was attempted/i);
    expect(screen.getByTestId('karoo-export-review')).toHaveAttribute('data-state', 'unknown');
    expect(screen.queryByRole('button', { name: /Confirm retry and send to Karoo/i })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(
      ([url, options]) => url.endsWith('/karoo-export-retry') && options?.method === 'POST',
    )).toHaveLength(1);
    expect(onExported).not.toHaveBeenCalled();
  });

  it('shows a safe failure state if the preview cannot load', async () => {
    installFetch({ previewReject: new Error('Karoo preview failed safely.') });
    renderReview();
    expect(await screen.findByTestId('karoo-export-status')).toHaveTextContent(/Export failed/i);
    expect(screen.getByRole('alert')).toBeInTheDocument();
  });

  it('shows configured:false state without allowing confirmation or authorization links', async () => {
    const fetchMock = installFetch({ auth: { configured: false, authorized: false, expires_at: null } });
    renderReview();
    await waitReady();
    expect(screen.getByTestId('karoo-auth-state')).toHaveTextContent(/Not configured/i);
    expect(screen.getByRole('checkbox', { name: /explicitly confirm/i })).toBeDisabled();
    expect(screen.getByRole('button', { name: /Confirm and send to Karoo/i })).toBeDisabled();
    expect(screen.queryByRole('button', { name: /Get authorization link/i })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([url]) => url === '/api/karoo/authorization-url')).toBe(false);
    expect(document.body.textContent).not.toMatch(/Bearer\s+[A-Za-z0-9]/);
  });

  it('safely renders an out-of-range authorization expiry without crashing', async () => {
    installFetch({ auth: { configured: true, authorized: true, expires_at: 1e20 } });
    renderReview();
    await waitReady();
    expect(screen.getByTestId('karoo-auth-state')).toHaveTextContent('Authorized.');
    expect(screen.getByRole('checkbox', { name: /explicitly confirm/i })).toBeEnabled();
  });

  it('marks a network error during export as unknown without automatic retry', async () => {
    const fetchMock = installFetch({ exportReject: new TypeError('network down') });
    const onExported = vi.fn();
    const user = userEvent.setup();
    renderReview({ onExported });
    await waitReady();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm/i }));
    await user.click(screen.getByRole('button', { name: /Confirm and send to Karoo/i }));
    expect(await screen.findByTestId('karoo-export-status')).toHaveTextContent(/Outcome unknown/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/check Hammerhead\/Karoo before manual reconciliation/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/No automatic retry was attempted/i);
    expect(screen.getByTestId('karoo-export-review')).toHaveAttribute('data-state', 'unknown');
    expect(fetchMock.mock.calls.filter(([url, options]) => url.endsWith('/karoo-export') && options?.method === 'POST')).toHaveLength(1);
    expect(onExported).not.toHaveBeenCalled();
  });

  it('shows a safe failed state for a stale/hash API rejection without claiming staging', async () => {
    installFetch({
      exportError: {
        status: 409,
        body: { error: 'SOURCE_HASH_MISMATCH', message: 'The reviewed workout source hash does not match the current generated draft.' },
      },
    });
    const user = userEvent.setup();
    renderReview();
    await waitReady();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm/i }));
    await user.click(screen.getByRole('button', { name: /Confirm and send to Karoo/i }));
    expect(await screen.findByTestId('karoo-export-status')).toHaveTextContent(/Export failed/i);
    expect(screen.getByTestId('karoo-export-status')).toHaveTextContent(/source hash does not match/i);
    expect(screen.queryByTestId('karoo-staged-success')).not.toBeInTheDocument();
    expect(screen.getByTestId('karoo-export-review')).toHaveAttribute('data-state', 'failed');
  });

  it('shows staged last-known state when the server reports an idempotent replay', async () => {
    const fetchMock = installFetch({
      exportResponse: { ...makeExport(), idempotent_replay: true },
    });
    const onExported = vi.fn();
    const user = userEvent.setup();
    renderReview({ onExported });
    await waitReady();
    await user.click(screen.getByRole('checkbox', { name: /explicitly confirm/i }));
    await user.click(screen.getByRole('button', { name: /Confirm and send to Karoo/i }));
    expect(await screen.findByTestId('karoo-staged-success')).toHaveTextContent(
      'Staged on Karoo. Open Workouts on your Karoo and start it when ready.',
    );
    expect(fetchMock.mock.calls.filter(([url, options]) => url.endsWith('/karoo-export') && options?.method === 'POST')).toHaveLength(1);
    expect(onExported).toHaveBeenCalledTimes(1);
  });
});
