// Server-only helpers for the staff session. The browser never sees a JWT: the access
// and refresh tokens live in httpOnly cookies on this site, and every staff API call
// goes through /api/proxy, which adds the token on the server.
import type { NextRequest, NextResponse } from "next/server";

export const API = (process.env.API_INTERNAL_URL || process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");

export const ACCESS_COOKIE = "sp_access";
export const REFRESH_COOKIE = "sp_refresh";
const ACCESS_MAX_AGE = 30 * 60;
const REFRESH_MAX_AGE = 7 * 24 * 3600;

function isHttps(req: NextRequest) {
  return (req.headers.get("x-forwarded-proto") ?? req.nextUrl.protocol.replace(":", "")) === "https";
}

function cookieOptions(req: NextRequest, maxAge: number) {
  // Lax keeps the cookies off cross-site POSTs; path /api keeps them off page requests.
  return { httpOnly: true, secure: isHttps(req), sameSite: "lax" as const, path: "/api", maxAge };
}

export function setTokens(req: NextRequest, res: NextResponse, access: string, refresh?: string | null) {
  res.cookies.set(ACCESS_COOKIE, access, cookieOptions(req, ACCESS_MAX_AGE));
  if (refresh) res.cookies.set(REFRESH_COOKIE, refresh, cookieOptions(req, REFRESH_MAX_AGE));
}

export function clearTokens(req: NextRequest, res: NextResponse) {
  res.cookies.set(ACCESS_COOKIE, "", cookieOptions(req, 0));
  res.cookies.set(REFRESH_COOKIE, "", cookieOptions(req, 0));
}

/** Rejects state-changing requests that do not come from this site's own pages. */
export function sameOrigin(req: NextRequest) {
  if (req.method === "GET" || req.method === "HEAD") return true;
  const origin = req.headers.get("origin");
  if (!origin) return false;
  try {
    return new URL(origin).host === (req.headers.get("x-forwarded-host") ?? req.headers.get("host"));
  } catch {
    return false;
  }
}

/** Headers passed on to Django so its rate limits and audit log see the real client. */
export function clientHeaders(req: NextRequest) {
  const h = new Headers();
  const xff = req.headers.get("x-forwarded-for");
  if (xff) h.set("X-Forwarded-For", xff);
  const ua = req.headers.get("user-agent");
  if (ua) h.set("User-Agent", ua);
  return h;
}
