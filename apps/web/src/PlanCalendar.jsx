import { useEffect, useMemo, useRef, useState } from 'react';
import { generateDraftPlan, getSavedPlan, nowTimestamp, saveRiderDecisions, saveSessionFeedback, schedulePilot } from './pilotApi';
import { KarooExportReview } from './KarooExportReview';

const WEEKDAY_LABELS = {
  mon: 'Monday',
  tue: 'Tuesday',
  wed: 'Wednesday',
  thu: 'Thursday',
  fri: 'Friday',
  sat: 'Saturday',
  sun: 'Sunday',
};
const WEEKDAY_KEYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];

function parseIsoDate(value) {
  const [year, month, day] = value.split('-').map(Number);
  return new Date(Date.UTC(year, month - 1, day));
}

function addDays(isoDate, days) {
  const value = parseIsoDate(isoDate);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

function weekdayKey(isoDate) {
  return WEEKDAY_KEYS[parseIsoDate(isoDate).getUTCDay()];
}

function shortSessionKey(sessionKey) {
  return String(sessionKey).slice(0, 8);
}

function findConfirmation(result, conflictId) {
  return result.confirmations.find((item) => item.conflict_id === conflictId) || null;
}

function selectionConflictFor(result, sessionKey) {
  return result.conflicts.find(
    (item) => item.kind === 'soft_conflict'
      && item.planned_session_key === sessionKey,
  ) || null;
}

function outsideConflictFor(result, alternativeId) {
  return result.conflicts.find(
    (item) => item.alternative_id === alternativeId
      && item.requires_explicit_rider_confirmation
      && !item.requires_alternative_selection,
  ) || null;
}

export function identityKey(identity) {
  const sessionKey = identity?.session_key || '';
  if (identity?.alternative_id) return `${sessionKey}|alternative:${identity.alternative_id}`;
  if (identity?.slot_id) return `${sessionKey}|slot:${identity.slot_id}`;
  return '';
}

function alternativeIdentity(alternative) {
  return { session_key: alternative.session_key, alternative_id: alternative.alternative_id };
}

function isConfirmedPlacement(result, alternative) {
  const alternativesForSession = (result?.placement_alternatives || [])
    .filter((item) => item.session_key === alternative.session_key);
  const selectionConflict = selectionConflictFor(result, alternative.session_key);
  if (selectionConflict) {
    const confirmation = findConfirmation(result, selectionConflict.conflict_id);
    if (
      confirmation?.status !== 'confirmed'
      || confirmation?.explicit_rider_confirmation !== true
      || confirmation?.selected_alternative_id !== alternative.alternative_id
    ) {
      return false;
    }
  } else if (alternativesForSession.length !== 1) {
    return false;
  }
  const outsideConflict = outsideConflictFor(result, alternative.alternative_id);
  if (outsideConflict) {
    const confirmation = findConfirmation(result, outsideConflict.conflict_id);
    if (
      confirmation?.status !== 'confirmed'
      || confirmation?.explicit_rider_confirmation !== true
    ) {
      return false;
    }
  }
  return true;
}

const FEEDBACK_STATUSES = ['scheduled', 'completed', 'skipped', 'missed'];
const FEEDBACK_STATUS_LABELS = {
  scheduled: 'Scheduled',
  completed: 'Completed',
  skipped: 'Skipped',
  missed: 'Missed',
};

function feedbackForIdentity(feedbackList, identity) {
  const key = identityKey(identity);
  return (feedbackList || []).find((item) => identityKey(item.session_identity) === key) || null;
}

const LAST_KNOWN_EXPORT_LABELS = {
  sending: 'sending — outcome not yet recorded',
  staged: 'staged on Karoo',
  failed: 'failed — review for explicit retry',
  unknown: 'outcome unknown — check Hammerhead/Karoo before manual reconciliation',
};

function latestExportForWorkout(exports, workoutId, generationId) {
  if (!Array.isArray(exports) || !workoutId || !generationId) return null;
  return exports.find(
    (item) => item?.workout_id === workoutId
      && item?.generation_id === generationId
      && item?.matches_current_source !== false,
  ) || null;
}

function GeneratedWorkoutPanel({ session, workout, onReviewKaroo, showKarooAction = false, lastKnownExport = null }) {
  if (!session) return null;
  const target = session.target_power_range;
  const targetText = target
    ? `${Math.round(target.low * 100)}–${Math.round(target.high * 100)}% FTP (${target.low}–${target.high} FTP fraction)`
    : session.intensity?.power_ftp_fraction != null
      ? `${session.intensity.power_ftp_fraction} FTP fraction`
      : 'Not recorded';
  return (
    <section className="generated-workout" aria-label="Generated draft workout">
      <h3>{workout?.name || `Synthetic ${session.session_intent || session.purpose || 'workout'}`}</h3>
      <p><strong>Purpose:</strong> {session.purpose}</p>
      <p><strong>Scheduled date:</strong> {session.scheduled_date}</p>
      <p><strong>Duration:</strong> {session.duration_minutes} min</p>
      <p><strong>Target:</strong> {targetText}</p>
      <p><strong>Zone:</strong> {session.zone_label || session.zone || 'Not recorded'}</p>
      {session.environment && <p><strong>Environment:</strong> {session.environment}</p>}
      <p className="helper">Draft/test-only generation — not an approved training plan.</p>
      {lastKnownExport && (
        <p className="helper" data-testid={`karoo-last-known-${workout?.workout_id || session.workout_id}`}>
          Last known export state: {LAST_KNOWN_EXPORT_LABELS[lastKnownExport.status] || lastKnownExport.status}.
        </p>
      )}
      {showKarooAction && onReviewKaroo && (
        <div className="candidate-actions">
          <button type="button" className="secondary" onClick={onReviewKaroo}>
            Review and send to Karoo
          </button>
        </div>
      )}
    </section>
  );
}

function SessionFeedbackControls({
  alternative,
  week,
  feedback,
  isReadOnly,
  saveState,
  onSave,
  onClear,
  onRetry,
}) {
  const [status, setStatus] = useState(feedback?.status || 'scheduled');
  const [rpeInput, setRpeInput] = useState(feedback?.rpe != null ? String(feedback.rpe) : '');
  const [validationError, setValidationError] = useState('');

  useEffect(() => {
    setStatus(feedback?.status || 'scheduled');
    setRpeInput(feedback?.rpe != null ? String(feedback.rpe) : '');
    setValidationError('');
  }, [feedback?.feedback_id, feedback?.status, feedback?.rpe]);

  const short = shortSessionKey(alternative.session_key);
  const statusLabelId = `status-${week}-${alternative.alternative_id}`;
  const rpeLabelId = `rpe-${week}-${alternative.alternative_id}`;
  const saving = saveState?.status === 'saving';

  if (isReadOnly) {
    return (
      <section className="session-feedback" aria-label={`Session ${short} feedback`}>
        <p className="helper">
          Recorded status: <strong>{FEEDBACK_STATUS_LABELS[feedback?.status || 'scheduled']}</strong>
          {feedback?.rpe != null ? ` · RPE ${feedback.rpe}` : ' · RPE not recorded'}
        </p>
      </section>
    );
  }

  function submitSave() {
    const trimmed = rpeInput.trim();
    let rpe;
    if (trimmed !== '') {
      if (!/^\d+$/.test(trimmed)) {
        setValidationError('RPE must be a whole number from 1 to 10.');
        return;
      }
      const parsed = Number(trimmed);
      if (!Number.isInteger(parsed) || parsed < 1 || parsed > 10) {
        setValidationError('RPE must be a whole number from 1 to 10.');
        return;
      }
      rpe = parsed;
    }
    setValidationError('');
    onSave({ status, rpe });
  }

  return (
    <section className="session-feedback" aria-label={`Session ${short} feedback`}>
      <div className="feedback-field">
        <label htmlFor={statusLabelId}>Session {short} status</label>
        <select
          id={statusLabelId}
          value={status}
          disabled={saving}
          onChange={(event) => {
            setValidationError('');
            setStatus(event.target.value);
          }}
        >
          {FEEDBACK_STATUSES.map((value) => (
            <option key={value} value={value}>{FEEDBACK_STATUS_LABELS[value]}</option>
          ))}
        </select>
      </div>
      <div className="feedback-field">
        <label htmlFor={rpeLabelId}>RPE for session {short} (optional 1–10)</label>
        <input
          id={rpeLabelId}
          type="number"
          min="1"
          max="10"
          step="1"
          inputMode="numeric"
          value={rpeInput}
          disabled={saving}
          onChange={(event) => {
            setValidationError('');
            setRpeInput(event.target.value);
          }}
        />
      </div>
      {validationError && <p role="alert" className="error">{validationError}</p>}
      <div className="candidate-actions">
        <button type="button" disabled={saving} onClick={submitSave}>
          Save session feedback
        </button>
        {feedback?.rpe != null && (
          <button type="button" className="secondary" disabled={saving} onClick={() => onClear({ status })}>
            Clear RPE
          </button>
        )}
      </div>
      {saving && <span role="status">Saving session feedback…</span>}
      {saveState?.status === 'saved' && <span role="status">Saved</span>}
      {saveState?.status === 'error' && (
        <div role="alert" className="error-box">
          <p>Save failed: {saveState.message || 'Unable to save session feedback.'}</p>
          {onRetry && <button type="button" className="secondary" onClick={onRetry}>Retry save</button>}
        </div>
      )}
    </section>
  );
}

function alternativeStates(result, alternative) {
  const states = new Set();
  const selectionConflict = selectionConflictFor(result, alternative.session_key);
  const selectionConfirmation = selectionConflict
    ? findConfirmation(result, selectionConflict.conflict_id)
    : null;
  const selectedHere = Boolean(
    selectionConflict
      && selectionConfirmation?.status === 'confirmed'
      && selectionConfirmation.selected_alternative_id === alternative.alternative_id,
  );
  const outsideConflict = outsideConflictFor(result, alternative.alternative_id);
  const outsideConfirmation = outsideConflict
    ? findConfirmation(result, outsideConflict.conflict_id)
    : null;

  if (selectionConflict) {
    if (!selectedHere) states.add('candidate');
    if (selectedHere) states.add('selected');
    if (selectionConfirmation?.status === 'declined') states.add('declined');
    if (outsideConfirmation) {
      if (outsideConfirmation.status === 'pending') states.add('pending');
      if (outsideConfirmation.status === 'confirmed') states.add('confirmed');
      if (outsideConfirmation.status === 'declined') states.add('declined');
    } else if (selectedHere) {
      states.add('confirmed');
    }
  } else if (outsideConfirmation) {
    if (outsideConfirmation.status === 'pending') states.add('pending');
    else if (outsideConfirmation.status === 'confirmed') states.add('confirmed');
    else if (outsideConfirmation.status === 'declined') states.add('declined');
    else states.add('candidate');
  } else {
    // A single eligible placement with no required confirmation is placed
    // deterministically by the scheduling boundary and counts as confirmed.
    states.add('confirmed');
  }
  return [...states];
}

function isBlockedDate(date, blockedDates) {
  return blockedDates.some((range) => (
    range.start_date && range.end_date && range.start_date <= date && date <= range.end_date
  ));
}

function placeholderLabel(placeholder) {
  if (placeholder.timing === 'start') return 'Start assessment placeholder (week 1) — counted toward cap';
  if (placeholder.timing === 'week_8') return 'Week-8 assessment placeholder (week 8) — counted toward cap';
  return `Assessment placeholder (week ${placeholder.week}) — counted toward cap`;
}

export function PlanCalendar({
  planRequest,
  headingRef,
  onAdjust,
  initialState = null,
  readOnly = false,
  onPlanSaved = () => {},
  onBackToCurrent = null,
}) {
  const initialVersion = initialState?.version || null;
  const initialPlan = initialState?.plan || null;
  const isReadOnly = Boolean(readOnly || initialState?.readOnly);

  const [result, setResult] = useState(initialVersion?.scheduling_result || null);
  const [placeholders, setPlaceholders] = useState(initialVersion?.assessment_placeholders || []);
  const [decisions, setDecisions] = useState(initialVersion?.rider_decisions || { confirmations: [] });
  const [feedback, setFeedback] = useState(initialVersion ? (initialState?.sessionFeedback || []) : []);
  const [feedbackSaveStates, setFeedbackSaveStates] = useState({});
  const [pendingFeedback, setPendingFeedback] = useState({});
  const [generation, setGeneration] = useState(initialState?.generation || null);
  const [generationStatus, setGenerationStatus] = useState(
    initialVersion && initialState?.generation ? 'saved' : 'idle',
  );
  const [karooReviewTarget, setKarooReviewTarget] = useState(null);
  const [karooExports, setKarooExports] = useState(initialState?.karooExports || []);
  const [generationError, setGenerationError] = useState('');
  const [plan, setPlan] = useState(initialPlan);
  const [currentVersion, setCurrentVersion] = useState(initialVersion);
  const [loading, setLoading] = useState(!initialVersion);
  const [error, setError] = useState('');
  const [diagnostics, setDiagnostics] = useState([]);
  const [saveStatus, setSaveStatus] = useState(initialVersion ? 'saved' : 'idle');
  const [saveError, setSaveError] = useState('');
  const [pendingDecisions, setPendingDecisions] = useState(null);
  const onPlanSavedRef = useRef(onPlanSaved);

  useEffect(() => {
    onPlanSavedRef.current = onPlanSaved;
  }, [onPlanSaved]);

  function applyPayload(payload, fallbackDecisions) {
    setResult(payload.scheduling_result);
    setPlaceholders(payload.assessment_placeholders || placeholders || []);
    if (payload.plan) setPlan(payload.plan);
    if (payload.current_version) setCurrentVersion(payload.current_version);
    if (payload.current_version?.rider_decisions) {
      setDecisions(payload.current_version.rider_decisions);
    } else if (fallbackDecisions) {
      setDecisions(fallbackDecisions);
    }
    if (Array.isArray(payload.session_feedback)) {
      setFeedback(payload.session_feedback);
    }
    if (Object.prototype.hasOwnProperty.call(payload, 'latest_generation')) {
      setGeneration(payload.latest_generation);
    } else if (payload.generation) {
      setGeneration(payload.generation);
    }
    if (Array.isArray(payload.karoo_exports)) {
      setKarooExports(payload.karoo_exports);
    }
  }

  function applySavedPlanPayload(payload) {
    const version = payload?.current_version;
    if (!payload?.plan || !version) return false;
    setPlan(payload.plan);
    setCurrentVersion(version);
    setResult(version.scheduling_result);
    setPlaceholders(version.assessment_placeholders || []);
    setDecisions(version.rider_decisions || { confirmations: [] });
    if (Array.isArray(payload.session_feedback)) {
      setFeedback(payload.session_feedback);
    }
    if (Object.prototype.hasOwnProperty.call(payload, 'latest_generation')) {
      setGeneration(payload.latest_generation);
    } else if (payload.generation) {
      setGeneration(payload.generation);
    }
    if (Array.isArray(payload.karoo_exports)) {
      setKarooExports(payload.karoo_exports);
      setKarooReviewTarget(null);
    }
    onPlanSavedRef.current(
      payload.plan,
      version,
      payload.session_feedback || [],
      Object.prototype.hasOwnProperty.call(payload, 'latest_generation')
        ? payload.latest_generation
        : undefined,
      Array.isArray(payload.karoo_exports) ? payload.karoo_exports : undefined,
    );
    return true;
  }

  function handleKarooExported(payload) {
    if (!payload?.plan || !payload?.current_version) return;
    const version = payload.current_version;
    setPlan(payload.plan);
    setCurrentVersion(version);
    setResult(version.scheduling_result);
    setPlaceholders(version.assessment_placeholders || []);
    setDecisions(version.rider_decisions || { confirmations: [] });
    if (Object.prototype.hasOwnProperty.call(payload, 'latest_generation')) {
      setGeneration(payload.latest_generation);
    }
    if (Array.isArray(payload.karoo_exports)) {
      setKarooExports(payload.karoo_exports);
    }
    onPlanSavedRef.current(
      payload.plan,
      version,
      feedback,
      Object.prototype.hasOwnProperty.call(payload, 'latest_generation')
        ? payload.latest_generation
        : undefined,
      Array.isArray(payload.karoo_exports) ? payload.karoo_exports : undefined,
    );
  }

  function notifyPlanSaved(payload) {
    if (payload.plan && payload.current_version) {
      const nextGeneration = Object.prototype.hasOwnProperty.call(payload, 'latest_generation')
        ? payload.latest_generation
        : (payload.generation || undefined);
      onPlanSavedRef.current(
        payload.plan,
        payload.current_version,
        payload.session_feedback || [],
        nextGeneration,
        Array.isArray(payload.karoo_exports) ? payload.karoo_exports : undefined,
      );
    }
  }

  async function loadInitialSchedule() {
    setLoading(true);
    setError('');
    setDiagnostics([]);
    try {
      const payload = await schedulePilot(planRequest, { confirmations: [] });
      applyPayload(payload, { confirmations: [] });
      setSaveStatus('saved');
      notifyPlanSaved(payload);
    } catch (requestError) {
      setError(requestError.message || 'Unable to schedule this request.');
      setDiagnostics(requestError.diagnostics || []);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (initialState) return;
    let active = true;
    async function initialLoad() {
      setLoading(true);
      setError('');
      setDiagnostics([]);
      try {
        const payload = await schedulePilot(planRequest, { confirmations: [] });
        if (!active) return;
        applyPayload(payload, { confirmations: [] });
        setSaveStatus('saved');
        notifyPlanSaved(payload);
      } catch (requestError) {
        if (!active) return;
        setError(requestError.message || 'Unable to schedule this request.');
        setDiagnostics(requestError.diagnostics || []);
      } finally {
        if (active) setLoading(false);
      }
    }
    initialLoad();
    return () => { active = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [planRequest, initialState]);

  async function persistDecisions(nextDecisions) {
    if (isReadOnly || !result || loading) return;
    setKarooReviewTarget(null);
    setLoading(true);
    setSaveStatus('saving');
    setSaveError('');
    setDiagnostics([]);
    setPendingDecisions(nextDecisions);
    try {
      let payload;
      if (plan?.plan_id) {
        payload = await saveRiderDecisions(plan.plan_id, nextDecisions, plan.revision);
      } else {
        // Backward-compatible fallback for simple mock responses without saved plan metadata.
        payload = await schedulePilot(planRequest, nextDecisions);
      }
      applyPayload(payload, nextDecisions);
      setSaveStatus('saved');
      setPendingDecisions(null);
      notifyPlanSaved(payload);
    } catch (requestError) {
      setSaveStatus('error');
      setSaveError(requestError.message || 'Unable to save rider decisions.');
      setDiagnostics(requestError.diagnostics || []);
    } finally {
      setLoading(false);
    }
  }

  const alternatives = result?.placement_alternatives || [];
  const blockedDates = (planRequest?.hard_constraints?.blocked_dates) || [];
  const planStart = result?.plan_start_date || planRequest.plan_start_date;
  const structuredExperience = planRequest?.structured_experience
    || currentVersion?.planning_request?.structured_experience;
  const isGenerationStale = Boolean(
    generation
    && (generation.stale || generation.scheduling_input_hash !== result?.input_hash),
  );
  const hasConfirmedPlacements = Boolean(
    result && alternatives.some((alternative) => isConfirmedPlacement(result, alternative)),
  );
  const generatedSessionsByKey = useMemo(() => {
    const map = new Map();
    if (!generation || isGenerationStale || generation.engine_output?.status !== 'generated') {
      return map;
    }
    for (const session of generation.engine_output.sessions || []) {
      if (session.session_key) map.set(session.session_key, session);
    }
    return map;
  }, [generation, isGenerationStale]);
  const generatedWorkoutsById = useMemo(() => {
    const map = new Map();
    if (!generation || isGenerationStale || generation.engine_output?.status !== 'generated') {
      return map;
    }
    for (const workout of generation.engine_output.workouts || []) {
      if (workout.workout_id) map.set(workout.workout_id, workout);
    }
    return map;
  }, [generation, isGenerationStale]);

  const alternativesByDate = useMemo(() => {
    const grouped = new Map();
    for (const alternative of alternatives) {
      if (!grouped.has(alternative.scheduled_date)) grouped.set(alternative.scheduled_date, []);
      grouped.get(alternative.scheduled_date).push(alternative);
    }
    return grouped;
  }, [alternatives]);

  const weekFeedbackCounts = useMemo(() => {
    const counts = {};
    for (const alternative of alternatives) {
      if (!isConfirmedPlacement(result, alternative)) continue;
      const feedbackRecord = feedbackForIdentity(feedback, alternativeIdentity(alternative));
      const status = feedbackRecord?.status || 'scheduled';
      if (!counts[alternative.week]) {
        counts[alternative.week] = { scheduled: 0, completed: 0, skipped: 0, missed: 0 };
      }
      counts[alternative.week][status] += 1;
    }
    return counts;
  }, [alternatives, result, feedback]);

  async function persistFeedback(identity, desired, { clearRpe = false, expectedRevision = plan.revision } = {}) {
    if (isReadOnly || loading || !plan?.plan_id) return;
    const key = identityKey(identity);
    setPendingFeedback((current) => ({
      ...current,
      [key]: { identity, status: desired.status, rpe: desired.rpe, clearRpe },
    }));
    setFeedbackSaveStates((current) => ({ ...current, [key]: { status: 'saving' } }));
    try {
      const payload = await saveSessionFeedback(plan.plan_id, {
        sessionIdentity: identity,
        status: desired.status,
        rpe: clearRpe ? undefined : desired.rpe,
        clearRpe,
        expectedRevision,
      });
      applyPayload(payload);
      setFeedbackSaveStates((current) => ({ ...current, [key]: { status: 'saved' } }));
      setPendingFeedback((current) => {
        const next = { ...current };
        delete next[key];
        return next;
      });
      notifyPlanSaved(payload);
    } catch (requestError) {
      setFeedbackSaveStates((current) => ({
        ...current,
        [key]: {
          status: 'error',
          message: requestError.message || 'Unable to save session feedback.',
        },
      }));
    }
  }

  async function persistGeneration(expectedRevision = plan.revision) {
    if (isReadOnly || loading || !plan?.plan_id) return;
    setKarooReviewTarget(null);
    setGenerationStatus('saving');
    setGenerationError('');
    try {
      const payload = await generateDraftPlan(plan.plan_id, expectedRevision);
      applyPayload(payload);
      if (payload.generation) setGeneration(payload.generation);
      setGenerationStatus('saved');
      notifyPlanSaved(payload);
    } catch (requestError) {
      setGenerationStatus('error');
      setGenerationError(requestError.message || 'Unable to generate draft workouts.');
    }
  }

  async function retryGeneration() {
    if (isReadOnly || loading || !plan?.plan_id) return;
    setGenerationStatus('saving');
    setGenerationError('');
    let expectedRevision = plan.revision;
    try {
      const latest = await getSavedPlan(plan.plan_id);
      if (applySavedPlanPayload(latest)) {
        expectedRevision = latest.plan.revision;
      }
    } catch (refreshError) {
      setGenerationStatus('error');
      setGenerationError(refreshError.message || 'Unable to refresh the latest plan revision before retry.');
      return;
    }
    await persistGeneration(expectedRevision);
  }

  async function retryFeedback(identity) {
    const key = identityKey(identity);
    const pending = pendingFeedback[key];
    if (!pending || loading || !plan?.plan_id) return;
    setFeedbackSaveStates((current) => ({ ...current, [key]: { status: 'saving' } }));
    let expectedRevision = plan.revision;
    try {
      // Refresh the latest saved revision before retrying so a 409 conflict
      // does not resend the same stale expected_revision forever.
      const latest = await getSavedPlan(plan.plan_id);
      if (applySavedPlanPayload(latest)) {
        expectedRevision = latest.plan.revision;
      }
    } catch (refreshError) {
      setFeedbackSaveStates((current) => ({
        ...current,
        [key]: {
          status: 'error',
          message: refreshError.message || 'Unable to refresh the latest plan revision before retry.',
        },
      }));
      return;
    }
    await persistFeedback(pending.identity, { status: pending.status, rpe: pending.rpe }, {
      clearRpe: pending.clearRpe,
      expectedRevision,
    });
  }

  function selectAlternative(alternative) {
    if (!result || loading || isReadOnly) return;
    const conflict = selectionConflictFor(result, alternative.session_key);
    if (!conflict) return;
    const sessionConflictIds = new Set(
      result.conflicts
        .filter((item) => item.planned_session_key === alternative.session_key
          && item.requires_explicit_rider_confirmation
          && !item.requires_alternative_selection)
        .map((item) => item.conflict_id),
    );
    const kept = decisions.confirmations.filter(
      (item) => item.conflict_id !== conflict.conflict_id && !sessionConflictIds.has(item.conflict_id),
    );
    persistDecisions({
      confirmations: [
        ...kept,
        {
          conflict_id: conflict.conflict_id,
          status: 'confirmed',
          explicit_rider_confirmation: true,
          confirmed_at: nowTimestamp(),
          selected_alternative_id: alternative.alternative_id,
        },
      ],
    });
  }

  function confirmOutsideConflict(conflict) {
    if (!result || loading || isReadOnly) return;
    const kept = decisions.confirmations.filter((item) => item.conflict_id !== conflict.conflict_id);
    persistDecisions({
      confirmations: [
        ...kept,
        {
          conflict_id: conflict.conflict_id,
          status: 'confirmed',
          explicit_rider_confirmation: true,
          confirmed_at: nowTimestamp(),
        },
      ],
    });
  }

  function declineConflict(conflict) {
    if (!result || loading || isReadOnly) return;
    const kept = decisions.confirmations.filter((item) => item.conflict_id !== conflict.conflict_id);
    persistDecisions({
      confirmations: [
        ...kept,
        {
          conflict_id: conflict.conflict_id,
          status: 'declined',
          explicit_rider_confirmation: false,
        },
      ],
    });
  }

  function declineSelection(conflict) {
    if (!result || loading || isReadOnly) return;
    const sessionConflictIds = new Set(
      result.conflicts
        .filter((item) => item.planned_session_key === conflict.planned_session_key
          && item.requires_explicit_rider_confirmation)
        .map((item) => item.conflict_id),
    );
    const kept = decisions.confirmations.filter((item) => !sessionConflictIds.has(item.conflict_id));
    persistDecisions({
      confirmations: [
        ...kept,
        {
          conflict_id: conflict.conflict_id,
          status: 'declined',
          explicit_rider_confirmation: false,
        },
      ],
    });
  }

  return (
    <div className="goal-copy calendar-page">
      <p className="eyebrow">
        {isReadOnly
          ? `Read-only saved plan · Version ${currentVersion?.version_number}`
          : 'Synthetic test-only fixture · 8-week Raise FTP'}
      </p>
      <h1 ref={headingRef} tabIndex="-1">Scheduling calendar</h1>
      {isReadOnly && (
        <p className="note" role="status">
          Viewing version {currentVersion?.version_number} of this saved plan in read-only mode.
          {onBackToCurrent && (
            <button type="button" className="secondary" onClick={onBackToCurrent}>Back to current plan</button>
          )}
        </p>
      )}
      <p className="lede">
        Candidates come from the existing local scheduling boundary. Nothing is ranked or preselected;
        choose a candidate explicitly or adjust your inputs.
      </p>
      <p className="helper">
        Structured training experience: <strong>{structuredExperience}</strong>
      </p>
      <div className="calendar-toolbar">
        {!isReadOnly && onAdjust && (
          <button type="button" className="secondary" onClick={onAdjust} disabled={loading}>Adjust inputs</button>
        )}
        {!isReadOnly && plan?.plan_id && (
          <button
            type="button"
            onClick={() => persistGeneration()}
            disabled={loading || generationStatus === 'saving' || !hasConfirmedPlacements}
            title={!hasConfirmedPlacements ? 'Confirm at least one calendar placement to generate a draft.' : undefined}
          >
            {generation ? 'Regenerate draft' : 'Generate draft'}
          </button>
        )}
        {generationStatus === 'saving' && <span role="status">Generating draft…</span>}
        {generationStatus === 'saved' && (
          <span
            role="status"
            className={generation?.engine_output?.status === 'blocked' ? 'field-warning' : 'save-status'}
          >
            {generation?.engine_output?.status === 'blocked' ? 'Draft blocked' : 'Draft saved'}
          </span>
        )}
        {result && <span className="badge">Status: {result.status}</span>}
        {!isReadOnly && saveStatus === 'saving' && <span role="status">Saving decisions…</span>}
        {!isReadOnly && saveStatus === 'saved' && <span role="status" className="save-status">Saved</span>}
        {!isReadOnly && saveStatus === 'error' && (
          <span role="status" className="field-warning">Save failed</span>
        )}
      </div>

      {plan && (
        <section className="plan-meta" aria-label="Saved plan details">
          <p className="helper">
            Saved plan: <strong>{plan.plan_id.slice(0, 8)}</strong> · Version <strong>{plan.current_version_number}</strong>
            {' '}· Revision <strong>{plan.revision}</strong>
          </p>
          <p className="helper">
            Created: <strong>{plan.created_at}</strong> · Updated: <strong>{plan.updated_at}</strong>
            {' '}· Rule set: <strong>{plan.rule_set_reference?.rule_set_version}</strong>
          </p>
        </section>
      )}

      {!isReadOnly && saveStatus === 'error' && (
        <div role="alert" className="error-box">
          <p>Save failed.</p>
          <p>{saveError}</p>
          {diagnostics.length > 0 && (
            <ul>
              {diagnostics.map((item) => (
                <li key={`${item.code}-${item.message}`}><strong>{item.code}</strong>: {item.message}</li>
              ))}
            </ul>
          )}
          {pendingDecisions && (
            <button type="button" className="secondary" onClick={() => persistDecisions(pendingDecisions)}>
              Retry save
            </button>
          )}
        </div>
      )}

      {!isReadOnly && generationStatus === 'error' && (
        <div role="alert" className="error-box" data-testid="generation-error">
          <p>Generate draft failed: {generationError || 'Unable to generate draft workouts.'}</p>
          <button type="button" className="secondary" onClick={retryGeneration}>Retry generate</button>
        </div>
      )}

      {karooReviewTarget && !isReadOnly && plan?.plan_id && (
        <KarooExportReview
          key={`${karooReviewTarget.session.workout_id}-${currentVersion?.version_number}`}
          planId={plan.plan_id}
          versionNumber={currentVersion?.version_number || plan.current_version_number}
          expectedRevision={plan.revision}
          session={karooReviewTarget.session}
          workout={karooReviewTarget.workout}
          onClose={() => setKarooReviewTarget(null)}
          onExported={handleKarooExported}
        />
      )}

      {!isReadOnly && generation && isGenerationStale && (
        <div role="status" className="error-box" data-testid="generation-stale">
          <p>Generation is stale because scheduling decisions changed. Regenerate draft to refresh workouts.</p>
        </div>
      )}

      {generation && !isGenerationStale && generation.engine_output?.status === 'blocked' && (
        <div role="alert" className="error-box" data-testid="generation-blocked">
          <p>Draft generation blocked.</p>
          <ul>
            {(generation.engine_output.diagnostics || []).map((item) => (
              <li key={`${item.code}-${item.message}`}><strong>{item.code}</strong>: {item.message}</li>
            ))}
          </ul>
        </div>
      )}

      <p className="note">
        Assessment placeholders count toward the weekly session cap (start assessment in week 1 and
        week-8 assessment in week 8). No assessment date, duration, or protocol is assigned.
      </p>

      {loading && <p role="status">Loading schedule from the local API…</p>}
      {error && (
        <div role="alert" className="error-box">
          <p>{error}</p>
          {diagnostics.length > 0 && (
            <ul>
              {diagnostics.map((item) => (
                <li key={`${item.code}-${item.message}`}><strong>{item.code}</strong>: {item.message}</li>
              ))}
            </ul>
          )}
          {!initialVersion && (
            <button type="button" className="secondary" onClick={loadInitialSchedule}>Retry loading schedule</button>
          )}
        </div>
      )}

      {result && result.conflicts.length > 0 && (
        <section className="conflicts-panel" aria-labelledby="conflicts-heading">
          <h2 id="conflicts-heading">Scheduling conflicts</h2>
          <ul className="conflict-list">
            {result.conflicts.map((conflict) => {
              const confirmation = findConfirmation(result, conflict.conflict_id);
              const isSelection = conflict.requires_alternative_selection;
              return (
                <li key={conflict.conflict_id} className="conflict-item" data-testid={`conflict-${conflict.conflict_id}`}>
                  <p className="conflict-heading">
                    <strong>{conflict.reason_code}</strong>{' '}
                    <span className="state-badge">{confirmation?.status || 'blocked'}</span>
                  </p>
                  <p>{conflict.message}</p>
                  {conflict.planned_session_key && (
                    <p className="helper">Session: {shortSessionKey(conflict.planned_session_key)}</p>
                  )}
                  {!isReadOnly && isSelection && confirmation?.status !== 'declined' && (
                    <button
                      type="button"
                      className="secondary"
                      disabled={loading}
                      aria-label={`Decline selection for session ${shortSessionKey(conflict.planned_session_key)}`}
                      onClick={() => declineSelection(conflict)}
                    >
                      Decline selection
                    </button>
                  )}
                  {isSelection && confirmation?.status === 'declined' && (
                    <p className="helper">Selection declined — choose another candidate or adjust inputs.</p>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {result && (
        <section className="calendar-weeks" aria-label="Eight-week plan calendar">
          {Array.from({ length: 8 }, (_, index) => index + 1).map((week) => {
            const weekStart = addDays(planStart, (week - 1) * 7);
            const weekPlaceholders = placeholders.filter((item) => item.week === week);
            const weekCounts = weekFeedbackCounts[week]
              || { scheduled: 0, completed: 0, skipped: 0, missed: 0 };
            return (
              <section key={week} className="calendar-week" aria-labelledby={`week-${week}-heading`}>
                <div className="week-header">
                  <h2 id={`week-${week}-heading`}>Week {week}</h2>
                  {weekPlaceholders.map((placeholder) => (
                    <span key={`${placeholder.timing}-${placeholder.week}`} className="badge">
                      {placeholderLabel(placeholder)}
                    </span>
                  ))}
                </div>
                <p className="week-feedback-summary" data-testid={`week-${week}-feedback-summary`}>
                  Scheduled: {weekCounts.scheduled} · Completed: {weekCounts.completed} ·{' '}
                  Skipped: {weekCounts.skipped} · Missed: {weekCounts.missed}
                </p>
                <ol className="calendar-days">
                  {Array.from({ length: 7 }, (_, offset) => addDays(weekStart, offset)).map((date) => {
                    const dayKey = weekdayKey(date);
                    const dayAlternatives = alternativesByDate.get(date) || [];
                    const blocked = isBlockedDate(date, blockedDates);
                    return (
                      <li key={date} className="calendar-day" aria-label={`${WEEKDAY_LABELS[dayKey]} ${date}`}>
                        <div className="day-heading">
                          <strong>{WEEKDAY_LABELS[dayKey]}</strong>
                          <span>{date}</span>
                          {blocked && <span className="state-badge state-declined">blocked</span>}
                        </div>
                        {dayAlternatives.map((alternative) => {
                          const states = alternativeStates(result, alternative);
                          const selectionConflict = selectionConflictFor(result, alternative.session_key);
                          const selectedHere = Boolean(
                            selectionConflict
                              && findConfirmation(result, selectionConflict.conflict_id)?.status === 'confirmed'
                              && findConfirmation(result, selectionConflict.conflict_id)?.selected_alternative_id === alternative.alternative_id,
                          );
                          const outsideConflict = outsideConflictFor(result, alternative.alternative_id);
                          const short = shortSessionKey(alternative.session_key);
                          return (
                            <article
                              key={alternative.alternative_id}
                              className="candidate-card"
                              data-testid={`candidate-card-${alternative.alternative_id}`}
                              aria-label={`Candidate session ${short} on ${alternative.scheduled_date}`}
                            >
                              <div className="candidate-title">
                                <strong>Session {short}</strong>
                                <span>{alternative.duration_minutes} min · {alternative.environment}</span>
                              </div>
                              <div className="state-row">
                                {states.map((state) => (
                                  <span key={state} className={`state-badge state-${state}`}>{state}</span>
                                ))}
                              </div>
                              {alternative.requires_explicit_rider_confirmation && (
                                <p className="helper">Outside weekday target — explicit rider confirmation required.</p>
                              )}
                              {!isReadOnly && selectionConflict && !selectedHere && (
                                <button
                                  type="button"
                                  disabled={loading}
                                  aria-label={`Choose option ${alternative.scheduled_date} session ${short}`}
                                  onClick={() => selectAlternative(alternative)}
                                >
                                  Choose this option
                                </button>
                              )}
                              {!isReadOnly && outsideConflict && (selectedHere || !selectionConflict) && (
                                <div className="candidate-actions">
                                  <button
                                    type="button"
                                    disabled={loading}
                                    aria-label={`Confirm outside-target session on ${alternative.scheduled_date}`}
                                    onClick={() => confirmOutsideConflict(outsideConflict)}
                                  >
                                    Confirm outside-target session
                                  </button>
                                  <button
                                    type="button"
                                    className="secondary"
                                    disabled={loading}
                                    aria-label={`Decline confirmation on ${alternative.scheduled_date}`}
                                    onClick={() => declineConflict(outsideConflict)}
                                  >
                                    Decline confirmation
                                  </button>
                                </div>
                              )}
                              {plan?.plan_id && isConfirmedPlacement(result, alternative) && (
                                <SessionFeedbackControls
                                  alternative={alternative}
                                  week={week}
                                  feedback={feedbackForIdentity(feedback, alternativeIdentity(alternative))}
                                  isReadOnly={isReadOnly}
                                  saveState={feedbackSaveStates[identityKey(alternativeIdentity(alternative))]}
                                  onSave={(desired) => persistFeedback(alternativeIdentity(alternative), desired)}
                                  onClear={(desired) => persistFeedback(
                                    alternativeIdentity(alternative),
                                    { status: desired.status },
                                    { clearRpe: true },
                                  )}
                                  onRetry={() => retryFeedback(alternativeIdentity(alternative))}
                                />
                              )}
                              {plan?.plan_id
                                && isConfirmedPlacement(result, alternative)
                                && generatedSessionsByKey.get(alternative.session_key) && (
                                <GeneratedWorkoutPanel
                                  session={generatedSessionsByKey.get(alternative.session_key)}
                                  workout={generatedWorkoutsById.get(
                                    generatedSessionsByKey.get(alternative.session_key)?.workout_id,
                                  )}
                                  showKarooAction={!isReadOnly && Boolean(
                                    generatedWorkoutsById.get(
                                      generatedSessionsByKey.get(alternative.session_key)?.workout_id,
                                    ),
                                  )}
                                  onReviewKaroo={() => setKarooReviewTarget({
                                    session: generatedSessionsByKey.get(alternative.session_key),
                                    workout: generatedWorkoutsById.get(
                                      generatedSessionsByKey.get(alternative.session_key)?.workout_id,
                                    ),
                                  })}
                                  lastKnownExport={latestExportForWorkout(
                                    karooExports,
                                    generatedSessionsByKey.get(alternative.session_key)?.workout_id,
                                    generation?.generation_id,
                                  )}
                                />
                              )}
                            </article>
                          );
                        })}
                      </li>
                    );
                  })}
                </ol>
              </section>
            );
          })}
        </section>
      )}
    </div>
  );
}
