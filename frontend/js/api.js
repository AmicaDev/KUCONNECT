// Envelope-aware API client. Same-origin: Vercel rewrites /api/* to the Render backend.
const API_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(message, status, errors = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
  hasCode(code) {
    return this.errors.some((e) => e.code === code);
  }
}

function getCookie(name) {
  const match = document.cookie.split("; ").find((row) => row.startsWith(name + "="));
  return match ? decodeURIComponent(match.split("=")[1]) : null;
}

const NETWORK_MESSAGE = "Cannot reach KU Connect. Check your connection and try again.";

// Django needs a csrftoken cookie before any unsafe request.
async function ensureCsrf() {
  if (getCookie("csrftoken")) return;
  try {
    await fetch(API_BASE + "/auth/csrf/", { credentials: "same-origin" });
  } catch (error) {
    throw new ApiError(NETWORK_MESSAGE, 0);
  }
}

// Returns the full envelope ({data, message, ...}).
export async function apiCall(path, { method = "GET", body, signal } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") {
    await ensureCsrf();
    const csrf = getCookie("csrftoken");
    if (csrf) headers["X-CSRFToken"] = csrf;
  }

  let response;
  try {
    response = await fetch(API_BASE + path, {
      method,
      headers,
      credentials: "same-origin",
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (error) {
    throw new ApiError(NETWORK_MESSAGE, 0);
  }

  if (response.status === 204) return { success: true, data: null, message: "", errors: [] };
  let payload = null;
  try {
    payload = await response.json();
  } catch (error) {
    // non-JSON response (for example a gateway error page)
  }
  if (!response.ok || !payload || payload.success === false) {
    throw new ApiError(
      (payload && payload.message) || "Something went wrong. Please try again.",
      response.status,
      (payload && payload.errors) || [],
    );
  }
  return payload;
}

// Returns just the data part of the envelope.
export async function apiRequest(path, options) {
  return (await apiCall(path, options)).data;
}
