const API_BASE_URL = "http://127.0.0.1:8000";

export async function getIncidents() {
  const response = await fetch(`${API_BASE_URL}/incidents`);

  if (!response.ok) {
    throw new Error("Failed to fetch incidents");
  }

  const data = await response.json();

  return Array.isArray(data) ? data : data.value ?? [];
}

export async function getMetricsSummary() {
  const response = await fetch(`${API_BASE_URL}/metrics/summary`);

  if (!response.ok) {
    throw new Error("Failed to fetch metrics summary");
  }

  return await response.json();
}
