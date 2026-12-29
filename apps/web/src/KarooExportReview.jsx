import { useEffect, useState } from 'react';
import {
  exportKarooWorkout,
  getKarooAuthStatus,
  getKarooAuthorizationUrl,
  previewKarooExport,
  retryKarooWorkout,
} from './pilotApi';

const MANUAL_RECONCILIATION_GUIDANCE =
  'Outcome unknown. The workout may have been staged; check Hammerhead/Karoo before manual reconciliation. No automatic retry was attempted.';

const STATE_LABELS = {
  idle: 'Idle — review not loaded.',
  checking: 'Checking Karoo authorization and export preview…',
  ready: 'Ready — review the exact workout and confirm.',
  sending: 'Sending the confirmed workout to Karoo…',
  staged: 'Staged on Karoo. Open Workouts on your Karoo and start it when ready.',
  failed: 'Export failed.',
  unknown: MANUAL_RECONCILIATION_GUIDANCE,
};

const EXPORT_STATE_LABELS = {
  sending: 'Sending — last known export state',
  staged: 'Staged on Karoo — last known export state',
  failed: 'Failed — last known export state',
  unknown: 'Unknown outcome — last known export state',
};

function exactNumber(value) {
  return typeof value === 'number' ? String(value) : String(value);
}

function authExpiryText(expiresAt) {
  if (typeof expiresAt !== 'number' || !Number.isFinite(expiresAt)) return '';
  const date = new Date(expiresAt * 1000);
  if (Number.isNaN(date.getTime())) return '';
  return ` (expires ${date.toISOString()})`;
}

function exactTargetText(step) {
  const target = step?.target || {};
  if (Object.prototype.hasOwnProperty.call(target, 'power_ftp_fraction')) {
    return `power_ftp_fraction = ${exactNumber(target.power_ftp_fraction)} FTP fraction`;
  }
  return 'Target not recorded';
}

function lastKnownMessage(record) {
  if (!record) return '';
  if (record.status === 'staged') {
    return 'Staged on Karoo. Open Workouts on your Karoo and start it when ready.';
  }
  if (record.status === 'failed') {
    return record.error_message || 'KarooMCP reported that the workout could not be staged.';
  }
  if (record.status === 'unknown') {
    return MANUAL_RECONCILIATION_GUIDANCE;
  }
  if (record.status === 'sending') {
    return 'A send attempt is recorded as in flight — last known export state; no automatic retry was attempted.';
  }
  return 'A send attempt is recorded but no final outcome is known — last known export state.';
}

export function KarooExportReview({
  planId,
  versionNumber,
  expectedRevision,
  session,
  workout,
  onClose,
  onExported,
}) {
  const [status, setStatus] = useState('idle');
  const [authStatus, setAuthStatus] = useState(null);
  const [authUrl, setAuthUrl] = useState('');
  const [authLoading, setAuthLoading] = useState(false);
  const [preview, setPreview] = useState(null);
  const [lastKnown, setLastKnown] = useState(null);
  const [confirmed, setConfirmed] = useState(false);
  const [retryConfirmed, setRetryConfirmed] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [loadNonce, setLoadNonce] = useState(0);

  useEffect(() => {
    let active = true;
    setStatus('checking');
    setErrorMessage('');
    setPreview(null);
    setLastKnown(null);
    setAuthStatus(null);
    setAuthUrl('');
    setConfirmed(false);
    setRetryConfirmed(false);
    Promise.all([
      getKarooAuthStatus(),
      previewKarooExport(planId, versionNumber, workout?.workout_id),
    ])
      .then(([authPayload, previewPayload]) => {
        if (!active) return;
        setAuthStatus(authPayload);
        setPreview(previewPayload.preview);
        setLastKnown(previewPayload.last_known_export || null);
        setStatus('ready');
      })
      .catch((requestError) => {
        if (!active) return;
        setErrorMessage(requestError.message || 'Unable to load the Karoo export review.');
        setStatus('failed');
      });
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [planId, versionNumber, workout?.workout_id, loadNonce]);

  async function loadAuthorizationUrl() {
    setAuthLoading(true);
    setErrorMessage('');
    try {
      const payload = await getKarooAuthorizationUrl();
      setAuthUrl(payload.authorization_url);
    } catch (requestError) {
      setErrorMessage(requestError.message || 'Unable to get the Karoo authorization URL.');
    } finally {
      setAuthLoading(false);
    }
  }

  async function recheckAuthorization() {
    setAuthLoading(true);
    setErrorMessage('');
    try {
      const payload = await getKarooAuthStatus();
      setAuthStatus(payload);
    } catch (requestError) {
      setErrorMessage(requestError.message || 'Unable to recheck Karoo authorization.');
    } finally {
      setAuthLoading(false);
    }
  }

  function applyExportOutcome(payload, record) {
    setLastKnown(record);
    setConfirmed(false);
    setRetryConfirmed(false);
    onExported(payload, record);
    if (record.status === 'staged') {
      setStatus('staged');
    } else if (record.status === 'unknown') {
      setErrorMessage(MANUAL_RECONCILIATION_GUIDANCE);
      setStatus('unknown');
    } else if (record.status === 'failed') {
      setErrorMessage(record.error_message || 'KarooMCP reported that the workout could not be staged.');
      setStatus('failed');
    } else {
      setErrorMessage(MANUAL_RECONCILIATION_GUIDANCE);
      setStatus('unknown');
    }
  }

  function handleNetworkUnknown() {
    setErrorMessage(MANUAL_RECONCILIATION_GUIDANCE);
    setStatus('unknown');
  }

  async function confirmAndSend() {
    if (status !== 'ready' || !confirmed || !preview) return;
    setStatus('sending');
    setErrorMessage('');
    try {
      const payload = await exportKarooWorkout(planId, versionNumber, workout.workout_id, {
        expectedRevision,
        sourceHash: preview.source_hash,
        confirm: true,
      });
      applyExportOutcome(payload, payload.export);
    } catch (requestError) {
      if (requestError.code === 'network_error') {
        handleNetworkUnknown();
      } else {
        setErrorMessage(requestError.message || 'Unable to send the workout to Karoo.');
        setStatus('failed');
      }
    }
  }

  async function confirmAndRetry() {
    if (!currentFailedExport || !retryConfirmed || !preview || status === 'sending') return;
    setStatus('sending');
    setErrorMessage('');
    try {
      const payload = await retryKarooWorkout(planId, versionNumber, workout.workout_id, {
        expectedRevision,
        sourceHash: preview.source_hash,
        confirm: true,
        failedExportId: currentFailedExport.export_id,
      });
      applyExportOutcome(payload, payload.export);
    } catch (requestError) {
      if (requestError.code === 'network_error') {
        handleNetworkUnknown();
      } else {
        setErrorMessage(requestError.message || 'Unable to retry the workout to Karoo.');
        setStatus('failed');
      }
    }
  }

  const authConfigured = authStatus?.configured !== false;
  const authAuthorized = authStatus?.authorized === true;
  const matchesCurrentSource = Boolean(lastKnown && lastKnown.matches_current_source);
  const currentFailedExport = matchesCurrentSource && lastKnown?.status === 'failed'
    ? lastKnown
    : null;
  const existingBlocksResend = Boolean(
    matchesCurrentSource && ['sending', 'staged', 'unknown', 'failed'].includes(lastKnown.status),
  );
  const canConfirm = status === 'ready'
    && Boolean(preview)
    && authConfigured
    && authAuthorized
    && confirmed
    && !existingBlocksResend;
  const canRetry = Boolean(preview)
    && Boolean(currentFailedExport)
    && authConfigured
    && authAuthorized
    && retryConfirmed
    && status !== 'sending'
    && status !== 'checking';

  return (
    <section
      className="karoo-review"
      aria-label="Review and send to Karoo"
      data-testid="karoo-export-review"
      data-state={status}
    >
      <div className="karoo-review-header">
        <h2>Review and send to Karoo</h2>
        <button type="button" className="secondary" onClick={onClose}>Close review</button>
      </div>

      <p
        role="status"
        aria-live="polite"
        className={`karoo-status karoo-status-${status}`}
        data-testid="karoo-export-status"
      >
        {status === 'staged' ? STATE_LABELS.staged : null}
        {status === 'unknown' ? STATE_LABELS.unknown : null}
        {status === 'failed' ? `${STATE_LABELS.failed} ${errorMessage}`.trim() : null}
        {status === 'ready' || status === 'checking' || status === 'sending' || status === 'idle'
          ? STATE_LABELS[status]
          : null}
      </p>

      <p className="helper karoo-provenance" data-testid="karoo-provenance">
        Generated draft / test-only workout — synthetic and non-actionable. Sending only stages this one
        workout on Karoo after your explicit confirmation. It does not start the ride, mark the session
        completed, activate the plan, or change any other workout.
      </p>

      {status === 'failed' && errorMessage && (
        <div role="alert" className="error-box">
          <p>{errorMessage}</p>
          <button type="button" className="secondary" onClick={() => setLoadNonce((value) => value + 1)}>
            Reload review
          </button>
        </div>
      )}

      {preview && (
        <div className="karoo-review-body">
          <section aria-label="Workout identity">
            <h3>{preview.workout_name}</h3>
            <p><strong>Workout name:</strong> {preview.workout_name}</p>
            <p><strong>Source workout name:</strong> {preview.source_workout_name}</p>
            <p><strong>Planned date:</strong> {preview.planned_date}</p>
            <p><strong>Session:</strong> {session?.purpose || session?.session_intent || 'Generated session'}</p>
            <p><strong>Provenance:</strong> draft/test-only, synthetic, non-actionable</p>
            <p className="helper">
              Plan {preview.plan_id} · Version {preview.plan_version_number} · Generation {preview.generation_id}
              · Session {preview.session_id} · Workout {preview.workout_id}
            </p>
            <p className="helper">Reviewed source hash: <code>{preview.source_hash}</code></p>
          </section>

          <section aria-label="Source workout steps">
            <h4>Source generated steps</h4>
            <ol>
              {(preview.source_steps || []).map((step) => (
                <li key={step.order}>
                  Step {step.order}: {step.step_type} · duration_seconds = {exactNumber(step.duration_seconds)} ·{' '}
                  target {exactTargetText(step)}
                </li>
              ))}
            </ol>
          </section>

          <section aria-label="Converted Karoo steps">
            <h4>Exact conversion sent to Karoo</h4>
            <ul>
              {(preview.converted_steps || []).map((step, index) => (
                <li key={`${step.type}-${index}`}>
                  type: {step.type} · duration_seconds: {exactNumber(step.duration_seconds)} · power:{' '}
                  {exactNumber(step.power)}
                </li>
              ))}
            </ul>
            <p className="helper">Exact KarooMCP create arguments (server-derived; the web client never supplies workout payloads; confirm: true is included only with the explicit export confirmation):</p>
            <pre data-testid="karoo-payload">{JSON.stringify(preview.karoo_create_arguments, null, 2)}</pre>
          </section>

          <section aria-label="Karoo authorization state">
            <h4>Karoo authorization state</h4>
            {authStatus?.configured === false && (
              <p className="field-warning" data-testid="karoo-auth-state">
                Not configured — KarooMCP URL and MCP bearer key are missing on the local server.
              </p>
            )}
            {authConfigured && authAuthorized && (
              <p className="save-status" data-testid="karoo-auth-state">
                Authorized{authExpiryText(authStatus?.expires_at)}.
              </p>
            )}
            {authConfigured && !authAuthorized && (
              <div data-testid="karoo-auth-state">
                <p className="field-warning">Not authorized — authorize Karoo before sending a workout.</p>
                <div className="candidate-actions">
                  <button
                    type="button"
                    className="secondary"
                    disabled={authLoading}
                    onClick={loadAuthorizationUrl}
                  >
                    Get authorization link
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={authLoading}
                    onClick={recheckAuthorization}
                  >
                    Recheck authorization
                  </button>
                </div>
                {authUrl && (
                  <p>
                    <a href={authUrl} target="_blank" rel="noreferrer">Open Karoo authorization</a>
                  </p>
                )}
              </div>
            )}
          </section>

          {lastKnown && (
            <section className="karoo-last-known" aria-label="Last known export state" data-testid="karoo-last-known">
              <h4>Last known export state</h4>
              <p className="helper">
                KarooMCP has no workout list/read API, so this is the last known export state from TrainAIR —
                it is not a live synchronization check.
              </p>
              <p>
                <strong>Status:</strong>{' '}
                {EXPORT_STATE_LABELS[lastKnown.status] || lastKnown.status}
                {' '}· <strong>Planned date:</strong> {lastKnown.planned_date}
              </p>
              <p>{lastKnownMessage(lastKnown)}</p>
              {lastKnown.hammerhead_workout_id && (
                <p><strong>Hammerhead workout ID:</strong> {lastKnown.hammerhead_workout_id}</p>
              )}
              {lastKnown.matches_current_source === false && (
                <p className="helper">
                  This state belongs to a different reviewed source hash. It does not match the current draft.
                </p>
              )}
              {lastKnown.error_code && (
                <p className="helper">Safe error code: {lastKnown.error_code}</p>
              )}
              {lastKnown.attempt_number && (
                <p className="helper" data-testid="karoo-last-known-attempt">
                  Attempt {lastKnown.attempt_number}
                  {lastKnown.retry_of_export_id ? ` · explicit retry of ${lastKnown.retry_of_export_id}` : ''}
                </p>
              )}
            </section>
          )}

          {status === 'staged' && (
            <div role="status" className="karoo-success" data-testid="karoo-staged-success">
              <p>Staged on Karoo. Open Workouts on your Karoo and start it when ready.</p>
              <p className="helper">
                This is the last known export state. The ride has not been started, the session has not been
                marked completed, and the plan has not become actionable.
              </p>
            </div>
          )}

          {(status === 'ready' || (status === 'failed' && currentFailedExport)) && (
            <div className="karoo-confirmation">
              {currentFailedExport ? (
                <>
                  <p className="field-warning" data-testid="karoo-retry-warning">
                    The last known export state is failed. An explicit retry creates a new export attempt
                    and keeps previous attempts and receipts; it requires a new confirmation.
                  </p>
                  <label htmlFor="karoo-retry-confirm-checkbox">
                    <input
                      id="karoo-retry-confirm-checkbox"
                      type="checkbox"
                      checked={retryConfirmed}
                      disabled={!authConfigured || !authAuthorized || status === 'sending'}
                      onChange={(event) => setRetryConfirmed(event.target.checked)}
                    />{' '}
                    I reviewed this failed generated draft/test-only workout and explicitly confirm retrying
                    this one workout to Karoo.
                  </label>
                  <div className="candidate-actions">
                    <button
                      type="button"
                      disabled={!canRetry}
                      onClick={confirmAndRetry}
                    >
                      Confirm retry and send to Karoo
                    </button>
                  </div>
                  {!authAuthorized && (
                    <p className="helper">Authorization is required before a retry confirmation can be sent.</p>
                  )}
                </>
              ) : existingBlocksResend ? (
                <p className="field-warning" data-testid="karoo-no-resend">
                  An export for this exact reviewed draft already exists ({lastKnown?.status} — last known export
                  state). No second remote create will be sent;{' '}
                  {lastKnown?.status === 'unknown'
                    ? 'check Hammerhead/Karoo before manual reconciliation.'
                    : 'check the last known export state above.'}
                </p>
              ) : (
                <>
                  <label htmlFor="karoo-confirm-checkbox">
                    <input
                      id="karoo-confirm-checkbox"
                      type="checkbox"
                      checked={confirmed}
                      disabled={!authConfigured || !authAuthorized}
                      onChange={(event) => setConfirmed(event.target.checked)}
                    />{' '}
                    I reviewed this generated draft/test-only workout and explicitly confirm sending this one
                    workout to Karoo.
                  </label>
                  <div className="candidate-actions">
                    <button
                      type="button"
                      disabled={!canConfirm}
                      onClick={confirmAndSend}
                    >
                      Confirm and send to Karoo
                    </button>
                  </div>
                  {!authAuthorized && (
                    <p className="helper">Authorization is required before the confirmation can be sent.</p>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
