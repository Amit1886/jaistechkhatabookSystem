const API_BASE = (import.meta.env.VITE_FASTAPI_URL || "http://127.0.0.1:8081").replace(/\/$/, "");
const TOKEN_KEY = "erp:fastapi:access";
const REFRESH_KEY = "erp:fastapi:refresh";

const JSON_HEADERS = { "Content-Type": "application/json", Accept: "application/json" };

function token() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

async function request(path, options = {}) {
  const url = path.startsWith("http") ? path : `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
  const headers = {
    ...JSON_HEADERS,
    ...(token() ? { Authorization: `Bearer ${token()}` } : {}),
    ...(options.headers || {}),
  };
  const response = await fetch(url, {
    credentials: "omit",
    headers,
    ...options,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed: ${response.status}`);
  }
  return response.json();
}

async function login(identifier = "Demotest3", password = "Demo@123") {
  const data = await request("/auth/login", {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({ identifier, password }),
  });
  localStorage.setItem(TOKEN_KEY, data.access_token || data.access || "");
  localStorage.setItem(REFRESH_KEY, data.refresh_token || data.refresh || "");
  return data;
}

async function ensureDemoSession() {
  if (token()) return { reused: true };
  return login();
}

export const enterpriseApi = {
  apiBase: API_BASE,
  login,
  ensureDemoSession,
  appConfig: () => request("/api/system/app-config/?platform=app"),
  liveData: () => request("/api/system/live-data/"),
  apiStatus: () => request("/api/system/api-status/"),
  sidebar: () => request("/menu/sidebar?platform=app"),
  engineDashboard: () => request("/dashboard/"),
  reports: () => request("/reports/catalog"),
  offlinePull: () => request("/offline/pull?models=commerce.product,commerce.invoice,khataapp.party"),
  formSchema: (key) => request(`/mobile/screen-metadata/${key}/`),
  command: (commandType, payload = {}, idempotencyKey = "") =>
    request("/api/gateway/commands/", {
      method: "POST",
      body: JSON.stringify({ command_type: commandType, payload, idempotency_key: idempotencyKey }),
    }),
  query: (queryKey, filters = {}) =>
    request("/api/gateway/queries/", {
      method: "POST",
      body: JSON.stringify({ query_key: queryKey, filters }),
    }),
  notifications: () => request("/api/system/live-data/").then((data) => ({ results: data.notifications || [] })),
  activityDashboard: () => request("/api/system/live-data/").then((data) => ({
    users_online: data.sales?.live_users || 0,
    active_devices: data.sales?.active_devices || 0,
  })),
  evaluatePolicy: (policyType, context = {}) =>
    request("/api/gateway/policies/evaluate/", {
      method: "POST",
      body: JSON.stringify({ policy_type: policyType, context }),
    }),
};

// ─── CRM API ────────────────────────────────────────────────────────────────
const DJANGO_BASE = (
  import.meta.env.VITE_DJANGO_URL ||
  (typeof window !== "undefined" && window.location.port === "8080" ? "http://127.0.0.1:8080" : "http://127.0.0.1:8080")
).replace(/\/$/, "");

async function djangoRequest(path, options = {}) {
  const url = `${DJANGO_BASE}${path.startsWith("/") ? path : `/${path}`}`;
  const headers = {
    "Content-Type": "application/json",
    Accept: "application/json",
    "X-CSRFToken": (() => {
      const match = document.cookie.match(/csrftoken=([^;]+)/);
      return match ? match[1] : "";
    })(),
    ...(options.headers || {}),
  };
  const response = await fetch(url, {
    credentials: "include",
    headers,
    ...options,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `CRM request failed: ${response.status}`);
  }
  if (response.status === 204) return null;
  return response.json();
}

export const crmApi = {
  // Customers
  customers: (params = "") => djangoRequest(`/crm/api/customers/?${params}`),
  customer: (id) => djangoRequest(`/crm/api/customers/${id}/`),
  createCustomer: (data) =>
    djangoRequest("/crm/api/customers/", { method: "POST", body: JSON.stringify(data) }),
  updateCustomer: (id, data) =>
    djangoRequest(`/crm/api/customers/${id}/`, { method: "PATCH", body: JSON.stringify(data) }),

  // Leads (via leads API router, mounted at /api/leads/)
  leads: (params = "") => djangoRequest(`/api/leads/leads/?${params}`),
  lead: (id) => djangoRequest(`/api/leads/leads/${id}/`),
  createLead: (data) =>
    djangoRequest("/api/leads/leads/", { method: "POST", body: JSON.stringify(data) }),
  updateLead: (id, data) =>
    djangoRequest(`/api/leads/leads/${id}/`, { method: "PATCH", body: JSON.stringify(data) }),
  archiveLead: (id) =>
    djangoRequest(`/api/leads/leads/${id}/`, { method: "PATCH", body: JSON.stringify({ is_archived: true }) }),
  convertLead: (id) =>
    djangoRequest(`/crm/leads/${id}/action/`, { method: "POST", body: new URLSearchParams({ action: "convert" }).toString(), headers: { "Content-Type": "application/x-www-form-urlencoded" } }),

  // Deals
  deals: (params = "") => djangoRequest(`/crm/api/deals/?${params}`),
  deal: (id) => djangoRequest(`/crm/api/deals/${id}/`),
  createDeal: (data) =>
    djangoRequest("/crm/api/deals/", { method: "POST", body: JSON.stringify(data) }),
  updateDeal: (id, data) =>
    djangoRequest(`/crm/api/deals/${id}/`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteDeal: (id) =>
    djangoRequest(`/crm/api/deals/${id}/`, { method: "DELETE" }),

  // Pipelines
  pipelines: () => djangoRequest("/crm/api/pipelines/"),
  pipelineStages: (pipelineId = "") =>
    djangoRequest(`/crm/api/pipeline-stages/${pipelineId ? `?pipeline=${pipelineId}` : ""}`),

  // Interactions
  interactions: (customerId = "") =>
    djangoRequest(`/crm/api/interactions/${customerId ? `?customer=${customerId}` : ""}`),
  createInteraction: (data) =>
    djangoRequest("/crm/api/interactions/", { method: "POST", body: JSON.stringify(data) }),
  completeInteraction: (id) =>
    djangoRequest(`/crm/api/interactions/${id}/complete/`, { method: "POST" }),

  // Follow-ups
  followups: (params = "") => djangoRequest(`/crm/api/followups/?${params}`),
  createFollowup: (data) =>
    djangoRequest("/crm/api/followups/", { method: "POST", body: JSON.stringify(data) }),
  completeFollowup: (id) =>
    djangoRequest(`/crm/api/followups/${id}/complete/`, { method: "POST" }),

  // Notes
  notes: (customerId = "") =>
    djangoRequest(`/crm/api/notes/${customerId ? `?customer=${customerId}` : ""}`),
  createNote: (data) =>
    djangoRequest("/crm/api/notes/", { method: "POST", body: JSON.stringify(data) }),

  // Calls
  calls: (customerId = "") =>
    djangoRequest(`/crm/api/calls/${customerId ? `?customer=${customerId}` : ""}`),
};

