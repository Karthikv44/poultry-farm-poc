// Thin wrapper around fetch — no auth needed (proof-of-concept)

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(url, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (err) {
    throw new ApiError("network", 0);
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {
      // ignore parse errors
    }
    throw new ApiError(detail, response.status);
  }
  return response.json();
}

export async function postScan(formData) {
  return request("/api/scan", { method: "POST", body: formData });
}

export async function postVerdict(id, value) {
  const form = new FormData();
  form.append("value", value);
  return request(`/api/scans/${id}/verdict`, { method: "POST", body: form });
}

export async function fetchScans({ page = 1, pageSize = 30, dateFrom, dateTo } = {}) {
  const params = new URLSearchParams({ page, page_size: pageSize });
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);
  return request(`/api/scans?${params}`);
}

export async function fetchDashboard({ dateFrom, dateTo } = {}) {
  const params = new URLSearchParams();
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);
  return request(`/api/dashboard?${params}`);
}

export function thumbUrl(id) {
  return `/api/scans/${id}/thumb`;
}

export function csvUrl({ dateFrom, dateTo } = {}) {
  const params = new URLSearchParams();
  if (dateFrom) params.set("date_from", dateFrom);
  if (dateTo) params.set("date_to", dateTo);
  return `/api/dashboard/csv?${params}`;
}
