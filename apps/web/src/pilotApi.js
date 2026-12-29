async function requestJson(url, options, fetchImpl, networkMessage) {
  let response;
  try {
    response = await fetchImpl(url, options);
  } catch (error) {
    const wrapped = new Error(networkMessage);
    wrapped.cause = error;
    wrapped.code = 'network_error';
    wrapped.diagnostics = [];
    throw wrapped;
  }

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const code = payload?.error || 'request_failed';
    let message = payload?.message || `The local scheduling API rejected the request (${code}).`;
    if (code === 'validation_error') {
      message = 'The planning request was rejected by the local scheduling API.';
    } else if (code === 'unsupported_media_type') {
      message = 'The local API requires Content-Type: application/json.';
    } else if (code === 'server_busy') {
      message = 'The local API is busy. Try again in a moment.';
    }
    const error = new Error(message);
    error.code = code;
    error.diagnostics = Array.isArray(payload?.diagnostics) ? payload.diagnostics : [];
    throw error;
  }

  if (!payload || typeof payload !== 'object') {
    const error = new Error('The local scheduling API returned an invalid response.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

const SCHEDULE_NETWORK_ERROR = 'The local scheduling API on 127.0.0.1 is not reachable. Start it from the repository root with the project Python environment (see apps/web/README.md).';
const STORAGE_NETWORK_ERROR = 'The local API on 127.0.0.1 is not reachable. Start it from the repository root with the project Python environment (see apps/web/README.md).';

export async function schedulePilot(planningRequest, riderDecisions, options = {}, fetchImpl = fetch) {
  let opts = options;
  let fetcher = fetchImpl;
  if (typeof options === 'function') {
    fetcher = options;
    opts = {};
  }
  const body = {
    planning_request: planningRequest,
    rider_decisions: riderDecisions,
  };
  if (opts.planId) body.plan_id = opts.planId;
  if (opts.expectedRevision !== undefined) body.expected_revision = opts.expectedRevision;
  if (opts.expectedVersion !== undefined) body.expected_version = opts.expectedVersion;
  if (opts.changeReason !== undefined) body.change_reason = opts.changeReason;
  const payload = await requestJson('/api/schedule', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }, fetcher, SCHEDULE_NETWORK_ERROR);
  if (!payload.scheduling_result) {
    const error = new Error('The local scheduling API returned an invalid response.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export async function postOnboardingSubmission(submission, fetchImpl = fetch) {
  return requestJson('/api/onboarding', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(submission),
  }, fetchImpl, STORAGE_NETWORK_ERROR);
}

export async function saveRiderDecisions(planId, riderDecisions, expectedRevision, fetchImpl = fetch) {
  return requestJson(`/api/plans/${encodeURIComponent(planId)}/decisions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      rider_decisions: riderDecisions,
      expected_revision: expectedRevision,
    }),
  }, fetchImpl, STORAGE_NETWORK_ERROR);
}

export async function generateDraftPlan(planId, expectedRevision, fetchImpl = fetch) {
  const payload = await requestJson(`/api/plans/${encodeURIComponent(planId)}/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ expected_revision: expectedRevision }),
  }, fetchImpl, STORAGE_NETWORK_ERROR);
  if (!payload.generation || !payload.generation.engine_output) {
    const error = new Error('The local API returned an invalid generation response.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export async function saveSessionFeedback(
  planId,
  { sessionIdentity, status, rpe, clearRpe = false, expectedRevision },
  fetchImpl = fetch,
) {
  const body = {
    session_identity: sessionIdentity,
    status,
    expected_revision: expectedRevision,
  };
  if (clearRpe) body.clear_rpe = true;
  else if (rpe !== undefined) body.rpe = rpe;
  return requestJson(`/api/plans/${encodeURIComponent(planId)}/session-feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }, fetchImpl, STORAGE_NETWORK_ERROR);
}

export async function getKarooAuthStatus(fetchImpl = fetch) {
  const payload = await requestJson('/api/karoo/auth-status', { method: 'GET' }, fetchImpl, STORAGE_NETWORK_ERROR);
  if (typeof payload.authorized !== 'boolean') {
    const error = new Error('The local API returned an invalid Karoo authorization status.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export async function getKarooAuthorizationUrl(fetchImpl = fetch) {
  const payload = await requestJson('/api/karoo/authorization-url', { method: 'GET' }, fetchImpl, STORAGE_NETWORK_ERROR);
  if (typeof payload.authorization_url !== 'string') {
    const error = new Error('The local API returned an invalid Karoo authorization URL.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export async function previewKarooExport(planId, versionNumber, workoutId, fetchImpl = fetch) {
  const payload = await requestJson(
    `/api/plans/${encodeURIComponent(planId)}/versions/${encodeURIComponent(versionNumber)}`
    + `/workouts/${encodeURIComponent(workoutId)}/karoo-export-preview`,
    { method: 'GET' },
    fetchImpl,
    STORAGE_NETWORK_ERROR,
  );
  if (!payload.preview || !payload.preview.karoo_create_arguments || !payload.preview.source_hash) {
    const error = new Error('The local API returned an invalid Karoo export preview.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export async function exportKarooWorkout(
  planId,
  versionNumber,
  workoutId,
  { expectedRevision, sourceHash, confirm = true },
  fetchImpl = fetch,
) {
  const payload = await requestJson(
    `/api/plans/${encodeURIComponent(planId)}/versions/${encodeURIComponent(versionNumber)}`
    + `/workouts/${encodeURIComponent(workoutId)}/karoo-export`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        expected_revision: expectedRevision,
        source_hash: sourceHash,
        confirm,
      }),
    },
    fetchImpl,
    STORAGE_NETWORK_ERROR,
  );
  if (!payload.export || !payload.plan) {
    const error = new Error('The local API returned an invalid Karoo export response.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export async function retryKarooWorkout(
  planId,
  versionNumber,
  workoutId,
  { expectedRevision, sourceHash, confirm = true, failedExportId },
  fetchImpl = fetch,
) {
  const payload = await requestJson(
    `/api/plans/${encodeURIComponent(planId)}/versions/${encodeURIComponent(versionNumber)}`
    + `/workouts/${encodeURIComponent(workoutId)}/karoo-export-retry`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        expected_revision: expectedRevision,
        source_hash: sourceHash,
        confirm,
        failed_export_id: failedExportId,
      }),
    },
    fetchImpl,
    STORAGE_NETWORK_ERROR,
  );
  if (!payload.export || !payload.plan) {
    const error = new Error('The local API returned an invalid Karoo export retry response.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export async function listSavedPlans(fetchImpl = fetch) {
  const payload = await requestJson('/api/plans', { method: 'GET' }, fetchImpl, STORAGE_NETWORK_ERROR);
  if (!Array.isArray(payload.plans)) {
    const error = new Error('The local API returned an invalid saved-plan list.');
    error.code = 'invalid_response';
    throw error;
  }
  return payload.plans;
}

export async function getSavedPlan(planId, fetchImpl = fetch) {
  const payload = await requestJson(`/api/plans/${encodeURIComponent(planId)}`, { method: 'GET' }, fetchImpl, STORAGE_NETWORK_ERROR);
  if (!payload.plan || !payload.current_version) {
    const error = new Error('The local API returned an invalid saved plan.');
    error.code = 'invalid_response';
    throw error;
  }
  return payload;
}

export async function getPlanVersion(planId, versionNumber, fetchImpl = fetch) {
  const payload = await requestJson(
    `/api/plans/${encodeURIComponent(planId)}/versions/${encodeURIComponent(versionNumber)}`,
    { method: 'GET' },
    fetchImpl,
    STORAGE_NETWORK_ERROR,
  );
  if (!payload.plan || !payload.version) {
    const error = new Error('The local API returned an invalid plan version.');
    error.code = 'invalid_response';
    throw error;
  }
  return payload;
}

export function nowTimestamp() {
  return new Date().toISOString();
}
