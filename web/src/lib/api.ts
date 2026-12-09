// Thin client for the Django API. Staff calls go to /api/proxy on this site, which adds
// the JWT from an httpOnly cookie, so no token is readable by page scripts. The farmer
// portal calls the API directly with its own short-lived, read-only token.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");
const STAFF_API = "/api/proxy";

const USER = "sp.user";
// Earlier versions kept tokens here; remove any left behind.
const OLD_TOKENS = ["sp.access", "sp.refresh"];

export type Role = "owner" | "clerk" | "accountant";

export interface Me {
  id: number;
  name: string;
  email: string;
  phone: string;
  role: Role;
  organization: { id: number; name: string; slug: string; min_payout: string; sms_signature: string; payouts_locked?: boolean };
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

function forgetLocal() {
  store()?.removeItem(USER);
  OLD_TOKENS.forEach((k) => store()?.removeItem(k));
}

/** Clears the session cookies on the server and the cached profile here. */
export function logout() {
  forgetLocal();
  void fetch("/api/auth/logout", { method: "POST" }).catch(() => undefined);
}

export async function login(email: string, password: string): Promise<Me> {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, body);
  OLD_TOKENS.forEach((k) => store()?.removeItem(k));
  store()?.setItem(USER, JSON.stringify(body.user));
  return body.user as Me;
}

export interface SignupInput {
  business_name: string;
  collection_point: string;
  county: string;
  name: string;
  email: string;
  phone: string;
  password: string;
}

export async function signup(data: SignupInput): Promise<Me> {
  const res = await fetch("/api/auth/signup", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, body);
  OLD_TOKENS.forEach((k) => store()?.removeItem(k));
  store()?.setItem(USER, JSON.stringify(body.user));
  return body.user as Me;
}

async function raw(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  // Paginated responses carry absolute API URLs in next/previous; send those through the proxy too.
  const rel = path.startsWith(API_URL) ? path.slice(API_URL.length) : path;
  const res = await fetch(`${STAFF_API}${rel}`, { ...init, headers, credentials: "same-origin" });
  // The proxy already tried the refresh token; a 401 here means the session is over.
  if (res.status === 401 && typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
    forgetLocal();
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

/** Fetch a CSV/PDF through the proxy and hand it to the browser as a download. */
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
