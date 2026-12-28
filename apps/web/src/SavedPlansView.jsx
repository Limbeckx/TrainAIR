import { useEffect, useState } from 'react';
import { listSavedPlans } from './pilotApi';

export function SavedPlansView({
  onBack,
  onOpenPlan,
  onOpenVersion,
  returning = false,
  returnError = '',
}) {
  const [plans, setPlans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [opening, setOpening] = useState('');
  const [openError, setOpenError] = useState('');

  async function loadPlans() {
    setLoading(true);
    setError('');
    try {
      const saved = await listSavedPlans();
      setPlans(saved);
    } catch (requestError) {
      setError(requestError.message || 'Unable to load saved plans.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError('');
      try {
        const saved = await listSavedPlans();
        if (!active) return;
        setPlans(saved);
      } catch (requestError) {
        if (!active) return;
        setError(requestError.message || 'Unable to load saved plans.');
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => { active = false; };
  }, []);

  async function open(action, label) {
    setOpening(label);
    setOpenError('');
    try {
      await action();
    } catch (requestError) {
      setOpenError(requestError.message || 'Unable to open the saved plan.');
    } finally {
      setOpening('');
    }
  }

  return (
    <div className="goal-copy saved-plans-page">
      <p className="eyebrow">Local SQLite storage · Synthetic rider</p>
      <h1>Saved plans</h1>
      <p className="lede">Resume a saved plan or open an earlier version read-only.</p>
      <div className="calendar-toolbar">
        <button
          type="button"
          className="secondary"
          onClick={onBack}
          disabled={returning || opening !== ''}
        >
          Back
        </button>
        <button type="button" className="secondary" onClick={loadPlans} disabled={loading || returning}>Refresh</button>
      </div>

      {returning && <p role="status">Returning to current plan…</p>}
      {returnError && (
        <div role="alert" className="error-box">
          <p>Unable to return to the current plan.</p>
          <p>{returnError}</p>
        </div>
      )}
      {loading && <p role="status">Loading saved plans…</p>}
      {error && (
        <div role="alert" className="error-box">
          <p>Unable to load saved plans.</p>
          <p>{error}</p>
          <button type="button" className="secondary" onClick={loadPlans}>Retry</button>
        </div>
      )}
      {!loading && !error && plans.length === 0 && (
        <p className="note" data-testid="saved-plans-empty">No saved plans yet. Complete onboarding and schedule a plan to save one.</p>
      )}
      {openError && (
        <div role="alert" className="error-box">
          <p>Unable to open the saved plan.</p>
          <p>{openError}</p>
        </div>
      )}
      {opening && <p role="status">Opening {opening}…</p>}

      {!loading && !error && plans.length > 0 && (
        <ul className="saved-plan-list">
          {plans.map((plan) => (
            <li key={plan.plan_id}>
              <article className="saved-plan-card" data-testid={`saved-plan-${plan.plan_id}`}>
                <h2>Plan {plan.plan_id.slice(0, 8)}</h2>
                <dl className="review-grid">
                  <div><dt>Status</dt><dd>{plan.status}</dd></div>
                  <div><dt>Created</dt><dd>{plan.created_at}</dd></div>
                  <div><dt>Updated</dt><dd>{plan.updated_at}</dd></div>
                  <div><dt>Rule-set version</dt><dd>{plan.rule_set_reference.rule_set_version}</dd></div>
                  <div><dt>Current version</dt><dd>{plan.current_version_number}</dd></div>
                  <div><dt>Revision</dt><dd>{plan.revision}</dd></div>
                </dl>
                <div className="calendar-toolbar">
                  <button
                    type="button"
                    disabled={opening !== ''}
                    onClick={() => open(() => onOpenPlan(plan.plan_id), 'current plan')}
                  >
                    Open current plan
                  </button>
                </div>
                <h3>Version history</h3>
                <ul className="version-list">
                  {plan.versions.map((version) => {
                    const isCurrent = version.version_number === plan.current_version_number;
                    return (
                      <li key={version.version_id} data-testid={`plan-version-${version.version_number}`}>
                        <div>
                          <strong>Version {version.version_number}</strong>{' '}
                          {isCurrent ? <span className="badge">current</span> : <span className="badge">read-only</span>}
                          <p className="helper">{version.created_at} · {version.change_reason}</p>
                        </div>
                        {!isCurrent && (
                          <button
                            type="button"
                            className="secondary"
                            disabled={opening !== ''}
                            aria-label={`Open version ${version.version_number} (read-only)`}
                            onClick={() => open(
                              () => onOpenVersion(plan.plan_id, version.version_number),
                              `version ${version.version_number}`,
                            )}
                          >
                            Open version {version.version_number} (read-only)
                          </button>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </article>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
