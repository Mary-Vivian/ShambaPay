import { NextRequest, NextResponse } from "next/server";

import { API, clientHeaders, sameOrigin, setTokens } from "@/lib/server/session";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return NextResponse.json({ detail: "Cross-site request refused." }, { status: 403 });
  const headers = clientHeaders(req);
  headers.set("Content-Type", "application/json");
  const upstream = await fetch(`${API}/auth/login/`, { method: "POST", headers, body: await req.text(), cache: "no-store" });
  const body = await upstream.json().catch(() => ({}));
  if (!upstream.ok) return NextResponse.json(body, { status: upstream.status });
  // Only the profile goes back to the browser; the tokens stay in httpOnly cookies.
  const res = NextResponse.json({ user: body.user });
  setTokens(req, res, body.access, body.refresh);
  return res;
}
