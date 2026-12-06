
const API_BASE = "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(message || `API error: ${response.status}`);
  }

  if (response.status === 204) return null;

  return response.json();
}

export const api = {
  health: () => request("/health"),

  getIncidents: () => request("/incidents"),
getEvents: () => request("/events"),
  getMetrics: () => request("/metrics/summary"),

  getResolutions: () => request("/resolutions"),

  createEvent: (data) =>
    request("/events", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  createIncident: (data) =>
    request("/incidents", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  diagnoseIncident: (id) =>
    request(`/incidents/${id}/diagnosis`, {
      method: "POST",
    }),

  recoverIncident: (id, data) =>
    request(`/incidents/${id}/recovery`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  approveIncident: (id, data) =>
    request(`/incidents/${id}/approval`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getAudit: (id) => request(`/incidents/${id}/audit`),

  getRecovery: (id) => request(`/incidents/${id}/recovery`),
  verifyRecovery: (id, attemptNumber) =>
  request(`/incidents/${id}/recovery/${attemptNumber}/verify`, {
    method: "POST",
  }),
};

export const getIncidents = () => api.getIncidents();
export const getMetrics = () => api.getMetrics();
export const getResolutions = () => api.getResolutions();
