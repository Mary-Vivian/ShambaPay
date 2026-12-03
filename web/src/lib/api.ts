// Thin client for the Django API. Tokens live in localStorage; an expired access
// token is refreshed once and the request retried.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");

const ACCESS = "sp.access";
const REFRESH = "sp.refresh";
const USER = "sp.user";

export type Role = "owner" | "clerk" | "accountant";

export interface Me {
  id: number;
  name: string;
  email: string;
  phone: string;
  role: Role;
  organization: { id: number; name: string; slug: string; min_payout: string; sms_signature: string };
  collection_point: { id: number; name: string; county: string } | null;
}

export class ApiError extends Error {
  status: number;
  fields: Record<string, string[]>;
  constructor(status: number, body: unknown) {
    const fields: Record<string, string[]> = {};
    let message = `Request failed (${status})`;
    if (body && typeof body === "object") {
      for (const [k, v] of Object.entries(body as Record<string, unknown>)) {
        fields[k] = Array.isArray(v) ? v.map(String) : [typeof v === "object" ? JSON.stringify(v) : String(v)];
      }
      const first = fields.detail?.[0] ?? fields.non_field_errors?.[0] ?? Object.entries(fields)[0]?.[1]?.[0];
      if (first) message = fields.detail || fields.non_field_errors ? first : `${Object.keys(fields)[0]}: ${first}`;
    }
    super(message);
    this.status = status;
    this.fields = fields;
  }
}

function store() {
  return typeof window === "undefined" ? null : window.localStorage;
}

export function getUser(): Me | null {
  try {
    const raw = store()?.getItem(USER);
    return raw ? (JSON.parse(raw) as Me) : null;
  } catch {
    return null;
  }
}

export function logout() {
  store()?.removeItem(ACCESS);
  store()?.removeItem(REFRESH);
  store()?.removeItem(USER);
}

export async function login(email: string, password: string): Promise<Me> {
  const res = await fetch(`${API_URL}/auth/login/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, body);
  store()?.setItem(ACCESS, body.access);
  store()?.setItem(REFRESH, body.refresh);
  store()?.setItem(USER, JSON.stringify(body.user));
  return body.user as Me;
}

async function refresh(): Promise<boolean> {
  const token = store()?.getItem(REFRESH);
  if (!token) return false;
  const res = await fetch(`${API_URL}/auth/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: token }),
  });
  if (!res.ok) return false;
  const body = await res.json();
  store()?.setItem(ACCESS, body.access);
  if (body.refresh) store()?.setItem(REFRESH, body.refresh);
  return true;
}

async function raw(path: string, init: RequestInit = {}, retry = true): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = store()?.getItem(ACCESS);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const res = await fetch(path.startsWith("http") ? path : `${API_URL}${path}`, { ...init, headers });
  if (res.status === 401 && retry && (await refresh())) return raw(path, init, false);
  if (res.status === 401 && typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
    logout();
    window.location.href = "/login";
  }
  return res;
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = init;
  const res = await raw(path, { ...rest, body: json !== undefined ? JSON.stringify(json) : rest.body });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, body);
  return body as T;
}

export const get = <T,>(path: string) => api<T>(path);
export const post = <T,>(path: string, json: unknown = {}) => api<T>(path, { method: "POST", json });
export const patch = <T,>(path: string, json: unknown) => api<T>(path, { method: "PATCH", json });

/** Fetch a CSV/PDF with the JWT and hand it to the browser as a download. */
export async function download(path: string, fallbackName: string) {
  const res = await raw(path);
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => ({})));
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") || "";
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export interface Page<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export function qs(params: Record<string, string | number | boolean | undefined | null>) {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}
