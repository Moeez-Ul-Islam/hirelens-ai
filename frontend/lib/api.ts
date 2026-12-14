import type { AuthResponse, Candidate, DashboardStats, Evaluation, Job, Match, Settings, UploadResult } from "./types";

/**
 * Resolve the API base URL.
 * - Explicit NEXT_PUBLIC_API_URL always wins (separate API host, Render, etc).
 * - Production with it unset/empty: same origin ("") so Vercel Services
 *   rewrites /api/* to the backend service. No CORS needed.
 * - Local development default: Django on localhost:8000.
 */
export function resolveApiUrl(
  configured: string | undefined,
  nodeEnv: string | undefined,
): string {
  const explicit = (configured || "").trim().replace(/\/$/, "");
  if (explicit) return explicit;
  if (nodeEnv === "production") return "";
  return "http://localhost:8000";
}

export const API_URL = resolveApiUrl(
  process.env.NEXT_PUBLIC_API_URL,
  process.env.NODE_ENV,
);
const TOKEN_KEY = "hirelens_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    // Purge any token persisted by older builds; tokens live only for the
    // tab session now, never in localStorage.
    window.localStorage.removeItem(TOKEN_KEY);
    return window.sessionStorage.getItem(TOKEN_KEY);
  } catch { return null; }
}
export function setToken(token: string | null) {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(TOKEN_KEY);
    if (token) window.sessionStorage.setItem(TOKEN_KEY, token);
    else window.sessionStorage.removeItem(TOKEN_KEY);
  } catch { /* storage unavailable */ }
}

function downloadFilename(disposition: string | null): string {
  if (disposition) {
    const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition);
    if (utf8) { try { return decodeURIComponent(utf8[1]); } catch { /* fall through */ } }
    const plain = /filename="?([^";]+)"?/i.exec(disposition);
    if (plain) return plain[1];
  }
  return "resume";
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}

function errorMessage(data: unknown, status: number): string {
  if (data && typeof data === "object") {
    const d = data as Record<string, unknown>;
    for (const key of ["detail", "error", "message", "non_field_errors"]) {
      const v = d[key];
      if (typeof v === "string") return v;
      if (Array.isArray(v) && v.length) return String(v[0]);
    }
    const first = Object.entries(d)[0];
    if (first) {
      const [k, v] = first;
      const msg = Array.isArray(v) ? String(v[0]) : typeof v === "string" ? v : "";
      if (msg) return `${k.replace(/_/g, " ")}: ${msg}`;
    }
  }
  if (status === 401) return "Your session has expired. Please sign in again.";
  if (status === 0) return "Could not reach the HireLens API. Check that the backend is running.";
  return `Request failed (${status}). Please try again.`;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const isForm = typeof FormData !== "undefined" && init.body instanceof FormData;
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: {
        ...(isForm ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Token ${token}` } : {}),
        ...(init.headers || {}),
      },
    });
  } catch {
    throw new ApiError(errorMessage(null, 0), 0);
  }
  const text = await res.text();
  let data: unknown = null;
  if (text) { try { data = JSON.parse(text); } catch { data = text; } }
  if (!res.ok) throw new ApiError(errorMessage(data, res.status), res.status);
  return data as T;
}

/** Accept a bare list or a paginated {results: []} envelope. */
export function asList<T>(data: T[] | { results?: T[] } | null | undefined): T[] {
  if (Array.isArray(data)) return data;
  if (data && Array.isArray(data.results)) return data.results;
  return [];
}

export const api = {
  register: (body: { email: string; password: string; name: string; company_name: string }) =>
    request<AuthResponse>("/api/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body: { email: string; password: string }) =>
    request<AuthResponse>("/api/auth/login", { method: "POST", body: JSON.stringify(body) }),
  me: () => request<{ user: AuthResponse["user"]; workspace: AuthResponse["workspace"]; role?: string }>("/api/auth/me"),
  // Revoke the token server-side. Callers must invoke this while the token
  // is still stored, then clear local state regardless of the outcome.
  logout: () => request<unknown>("/api/auth/logout", { method: "POST", body: JSON.stringify({}) }),

  dashboard: () => request<DashboardStats>("/api/dashboard/stats"),

  candidates: async (params: { search?: string; status?: string; source?: string; ordering?: string } = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v) q.set(k, v); });
    const qs = q.toString();
    return asList(await request<Candidate[] | { results: Candidate[] }>(`/api/candidates/${qs ? `?${qs}` : ""}`));
  },
  candidate: (id: string) => request<Candidate>(`/api/candidates/${id}/`),
  // Authenticated resume download: the file is private, so fetch it as a
  // blob with the Authorization header instead of linking to a raw URL.
  downloadResume: async (id: string | number): Promise<void> => {
    const token = getToken();
    let res: Response;
    try {
      res = await fetch(`${API_URL}/api/candidates/${encodeURIComponent(String(id))}/resume/download/`, {
        headers: token ? { Authorization: `Token ${token}` } : {},
      });
    } catch {
      throw new ApiError(errorMessage(null, 0), 0);
    }
    if (!res.ok) {
      let data: unknown = null;
      const text = await res.text().catch(() => "");
      if (text) { try { data = JSON.parse(text); } catch { data = text; } }
      throw new ApiError(errorMessage(data, res.status), res.status);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = downloadFilename(res.headers.get("Content-Disposition"));
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  },
  updateCandidateStatus: (id: string | number, status: string) =>
    request<Candidate>(`/api/candidates/${id}/`, { method: "PATCH", body: JSON.stringify({ status }) }),
  evaluateCandidate: (id: string | number) =>
    request<Evaluation>(`/api/candidates/${id}/evaluate/`, { method: "POST", body: JSON.stringify({}) }),
  uploadCandidate: async (file: File, opts: { job_id?: string; name?: string } = {}): Promise<UploadResult> => {
    const contentType = file.name.toLowerCase().endsWith(".pdf")
      ? "application/pdf"
      : "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
    let sha256 = "";
    try {
      if (typeof crypto !== "undefined" && crypto.subtle) {
        const digest = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
        sha256 = Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, "0")).join("");
      }
    } catch { sha256 = ""; }

    // Preferred free-tier path: browser PUTs directly to private R2/S3 with
    // a short-lived presigned URL, bypassing Vercel request-body limits.
    let directPhase = "presign";
    try {
      const presign = await request<{
        direct_upload: boolean;
        upload_id?: number;
        object_key?: string;
        upload_url?: string;
        headers?: Record<string, string>;
        reason?: string;
      }>("/api/candidates/upload/presign/", {
        method: "POST",
        body: JSON.stringify({
          filename: file.name, content_type: contentType,
          size_bytes: file.size, sha256: sha256 || undefined,
        }),
      });
      if (presign.direct_upload && presign.upload_url && presign.object_key && presign.upload_id) {
        directPhase = "put";
        const put = await fetch(presign.upload_url, {
          method: "PUT",
          headers: presign.headers || { "Content-Type": contentType },
          body: file,
        });
        if (!put.ok) throw new ApiError(`Direct storage upload failed (${put.status}). Check the private bucket CORS rule.`, put.status);
        directPhase = "complete";
        return request<UploadResult>("/api/candidates/upload/complete/", {
          method: "POST",
          body: JSON.stringify({
            upload_id: presign.upload_id, object_key: presign.object_key,
            job_id: opts.job_id || undefined, name: opts.name?.trim() || undefined,
          }),
        });
      }
    } catch (err) {
      // Completion errors are surfaced directly: the object may already
      // have been accepted, and multipart retry could confuse the result.
      if (directPhase === "complete") throw err;
      // A failed presign/PUT can fall back only when the file is small
      // enough for the hosting platform request-body limit.
      if (err instanceof ApiError && err.message.includes("Direct storage upload failed") && file.size > 4 * 1024 * 1024) {
        throw err;
      }
      if (file.size > 4 * 1024 * 1024) {
        throw new ApiError("Direct upload is unavailable and this file is too large for the fallback upload limit. Configure private R2/S3 storage and bucket CORS.", 413);
      }
    }

    const form = new FormData();
    form.append("file", file);
    if (opts.job_id) form.append("job_id", opts.job_id);
    if (opts.name?.trim()) form.append("name", opts.name.trim());
    return request<UploadResult>("/api/candidates/upload/", { method: "POST", body: form });
  },

  jobs: async () => asList(await request<Job[] | { results: Job[] }>("/api/jobs/")),
  job: (id: string) => request<Job>(`/api/jobs/${id}/`),
  createJob: (body: Partial<Job>) => request<Job>("/api/jobs/", { method: "POST", body: JSON.stringify(body) }),
  matchCandidate: (jobId: string | number, candidateId: string | number) =>
    request<Match>(`/api/jobs/${jobId}/match/${candidateId}/`, { method: "POST", body: JSON.stringify({}) }),

  settings: () => request<Settings>("/api/settings/"),
};
