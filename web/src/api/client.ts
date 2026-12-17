// Small fetch wrapper for /api/v1 (the Vite dev server proxies /api to FastAPI).
import type { Health, Job, JobList, Stats, Templates } from "../types/api";

const BASE = "/api/v1";
const KEY = import.meta.env.VITE_PN_API_KEY as string | undefined;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (KEY) headers.set("X-API-Key", KEY);
  let res: Response;
  try {
    res = await fetch(BASE + path, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach PN Studio. Check that the server is running.");
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status}).`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = "Some details are missing or not valid.";
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, {
    method: "POST",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });

export const api = {
  health: () => request<Health>("/health"),
  templates: () => request<Templates>("/templates"),
  createJob: (form: FormData) => request<Job>("/jobs", { method: "POST", body: form }),
  job: (id: string) => request<Job>(`/jobs/${encodeURIComponent(id)}`),
  jobs: (limit = 20, offset = 0) => request<JobList>(`/jobs?limit=${limit}&offset=${offset}`),
  choose: (id: string, option: "A" | "B") => post<Job>(`/jobs/${id}/choose`, { option }),
  reject: (id: string) => post<Job>(`/jobs/${id}/reject`),
  cancel: (id: string) => post<Job>(`/jobs/${id}/cancel`),
  stats: () => request<Stats>("/admin/stats"),
};
