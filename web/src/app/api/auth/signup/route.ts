import { NextRequest, NextResponse } from "next/server";

import { API, clientHeaders, sameOrigin, setTokens } from "@/lib/server/session";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return NextResponse.json({ detail: "Cross-site request refused." }, { status: 403 });
  const headers = clientHeaders(req);
  headers.set("Content-Type", "application/json");
  const upstream = await fetch(`${API}/auth/signup/`, { method: "POST", headers, body: await req.text(), cache: "no-store" });
  const body = await upstream.json().catch(() => ({}));
  if (!upstream.ok) return NextResponse.json(body, { status: upstream.status });
  // Same as login: the new owner is signed in, and the tokens stay in httpOnly cookies.
  const res = NextResponse.json({ user: body.user }, { status: 201 });
  setTokens(req, res, body.access, body.refresh);
  return res;
}
