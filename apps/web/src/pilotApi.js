export async function schedulePilot(planningRequest, riderDecisions, fetchImpl = fetch) {
  let response;
  try {
    response = await fetchImpl('/api/schedule', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        planning_request: planningRequest,
        rider_decisions: riderDecisions,
      }),
    });
  } catch (error) {
    const wrapped = new Error('The local scheduling API on 127.0.0.1 is not reachable. Start it from the repository root with the project Python environment (see apps/web/README.md).');
    wrapped.cause = error;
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
    const message = code === 'validation_error'
      ? 'The planning request was rejected by the local scheduling API.'
      : payload?.message || `The local scheduling API rejected the request (${code}).`;
    const error = new Error(message);
    error.code = code;
    error.diagnostics = Array.isArray(payload?.diagnostics) ? payload.diagnostics : [];
    throw error;
  }

  if (!payload || !payload.scheduling_result) {
    const error = new Error('The local scheduling API returned an invalid response.');
    error.code = 'invalid_response';
    error.diagnostics = [];
    throw error;
  }
  return payload;
}

export function nowTimestamp() {
  return new Date().toISOString();
}
