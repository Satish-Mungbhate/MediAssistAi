const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
let csrfToken = null;

export async function apiRequest(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  const isForm = options.body instanceof FormData;
  if (options.body && !isForm && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  if (! ["GET", "HEAD", "OPTIONS"].includes(method)) {
    csrfToken = csrfToken || readCsrfCookie();
    if (csrfToken) headers.set("X-CSRF-Token", csrfToken);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options, method, headers, credentials: "include",
  });
  const headerToken = response.headers.get("X-CSRF-Token");
  if (headerToken) csrfToken = headerToken;
  const payload = response.status === 204 ? null : await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = payload?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  if (payload?.csrf_token) csrfToken = payload.csrf_token;
  csrfToken = csrfToken || readCsrfCookie();
  return payload;
}

function readCsrfCookie() {
  if (typeof document === "undefined") return null;
  const entry = document.cookie.split("; ").find((v) => v.startsWith("ma_csrf="));
  return entry ? decodeURIComponent(entry.split("=").slice(1).join("=")) : null;
}

export const authApi = {
  register: (data) => apiRequest("/api/auth/register", { method: "POST", body: JSON.stringify(data) }),
  login: (data) => apiRequest("/api/auth/login", { method: "POST", body: JSON.stringify(data) }),
  me: () => apiRequest("/api/auth/me"),
  logout: () => apiRequest("/api/auth/logout", { method: "POST" }),
};

export { API_BASE };
