import { useEffect, useMemo, useState } from 'react';
import { nowTimestamp, schedulePilot } from './pilotApi';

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

export function PlanCalendar({ planRequest, headingRef, onAdjust }) {
  const [response, setResponse] = useState(null);
  const [decisions, setDecisions] = useState({ confirmations: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [diagnostics, setDiagnostics] = useState([]);

  useEffect(() => {
    let active = true;
    async function initialLoad() {
      setLoading(true);
      setError('');
      setDiagnostics([]);
      try {
        const payload = await schedulePilot(planRequest, { confirmations: [] });
        if (!active) return;
        setResponse(payload);
        setDecisions({ confirmations: [] });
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
  }, [planRequest]);

  async function requestSchedule(nextDecisions) {
    setLoading(true);
    setError('');
    setDiagnostics([]);
    try {
      const payload = await schedulePilot(planRequest, nextDecisions);
      setResponse(payload);
      setDecisions(nextDecisions);
    } catch (requestError) {
      setError(requestError.message || 'Unable to schedule this request.');
      setDiagnostics(requestError.diagnostics || []);
    } finally {
      setLoading(false);
    }
  }

  const result = response?.scheduling_result || null;
  const alternatives = result?.placement_alternatives || [];
  const blockedDates = planRequest.hard_constraints.blocked_dates || [];
  const placeholders = response?.assessment_placeholders || [];
  const planStart = result?.plan_start_date || planRequest.plan_start_date;

  const alternativesByDate = useMemo(() => {
    const grouped = new Map();
    for (const alternative of alternatives) {
      if (!grouped.has(alternative.scheduled_date)) grouped.set(alternative.scheduled_date, []);
      grouped.get(alternative.scheduled_date).push(alternative);
    }
    return grouped;
  }, [alternatives]);

  function selectAlternative(alternative) {
    if (!result || loading) return;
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
    requestSchedule({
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
    if (!result || loading) return;
    const kept = decisions.confirmations.filter((item) => item.conflict_id !== conflict.conflict_id);
    requestSchedule({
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
    if (!result || loading) return;
    const kept = decisions.confirmations.filter((item) => item.conflict_id !== conflict.conflict_id);
    requestSchedule({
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
    if (!result || loading) return;
    const sessionConflictIds = new Set(
      result.conflicts
        .filter((item) => item.planned_session_key === conflict.planned_session_key
          && item.requires_explicit_rider_confirmation)
        .map((item) => item.conflict_id),
    );
    const kept = decisions.confirmations.filter((item) => !sessionConflictIds.has(item.conflict_id));
    requestSchedule({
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
      <p className="eyebrow">Synthetic test-only fixture · 8-week Raise FTP</p>
      <h1 ref={headingRef} tabIndex="-1">Scheduling calendar</h1>
      <p className="lede">
        Candidates come from the existing local scheduling boundary. Nothing is ranked or preselected;
        choose a candidate explicitly or adjust your inputs.
      </p>
      <p className="helper">
        Structured training experience: <strong>{planRequest.structured_experience}</strong>
      </p>
      <div className="calendar-toolbar">
        <button type="button" className="secondary" onClick={onAdjust}>Adjust inputs</button>
        {result && <span className="badge">Status: {result.status}</span>}
      </div>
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
                  {isSelection && confirmation?.status !== 'declined' && (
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
                              {selectionConflict && !selectedHere && (
                                <button
                                  type="button"
                                  disabled={loading}
                                  aria-label={`Choose option ${alternative.scheduled_date} session ${short}`}
                                  onClick={() => selectAlternative(alternative)}
                                >
                                  Choose this option
                                </button>
                              )}
                              {outsideConflict && (selectedHere || !selectionConflict) && (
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
