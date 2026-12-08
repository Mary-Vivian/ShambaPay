// Forwards staff API calls to Django with the access token from the httpOnly cookie.
// On a 401 it swaps the refresh token for a new access token once and retries.
import { NextRequest, NextResponse } from "next/server";

import { ACCESS_COOKIE, API, REFRESH_COOKIE, clearTokens, clientHeaders, sameOrigin, setTokens } from "@/lib/server/session";

export const dynamic = "force-dynamic";

const PASS_RESPONSE_HEADERS = ["content-type", "content-disposition"];

async function call(req: NextRequest, body: ArrayBuffer | undefined, access: string | undefined) {
  // Keep the exact path, trailing slash included (Django's URLs end in one; report files do not).
  const path = req.nextUrl.pathname.replace(/^\/api\/proxy/, "");
  const headers = clientHeaders(req);
  const type = req.headers.get("content-type");
  if (type) headers.set("Content-Type", type);
  headers.set("Accept", req.headers.get("accept") ?? "application/json");
  if (access) headers.set("Authorization", `Bearer ${access}`);
  return fetch(`${API}${path}${req.nextUrl.search}`, { method: req.method, headers, body, cache: "no-store", redirect: "manual" });
}

async function handle(req: NextRequest) {
  if (!sameOrigin(req)) return NextResponse.json({ detail: "Cross-site request refused." }, { status: 403 });
  const body = req.method === "GET" || req.method === "HEAD" ? undefined : await req.arrayBuffer();
  let access = req.cookies.get(ACCESS_COOKIE)?.value;
  const refresh = req.cookies.get(REFRESH_COOKIE)?.value;
  let renewed: { access: string; refresh?: string } | null = null;

  let upstream = access ? await call(req, body, access) : null;
  if ((!upstream || upstream.status === 401) && refresh) {
    const r = await fetch(`${API}/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    });
    if (r.ok) {
      renewed = await r.json();
      access = renewed!.access;
      upstream = await call(req, body, access);
    }
  }
  if (!upstream) upstream = await call(req, body, undefined);

  const headers = new Headers();
  for (const h of PASS_RESPONSE_HEADERS) {
    const v = upstream.headers.get(h);
    if (v) headers.set(h, v);
  }
  headers.set("Cache-Control", "no-store");
  const res = new NextResponse(upstream.status === 204 ? null : await upstream.arrayBuffer(), { status: upstream.status, headers });
  if (renewed) setTokens(req, res, renewed.access, renewed.refresh);
  if (upstream.status === 401) clearTokens(req, res);
  return res;
}

export const GET = handle;
export const POST = handle;
export const PATCH = handle;
export const PUT = handle;
export const DELETE = handle;
