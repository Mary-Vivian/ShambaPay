import { NextRequest, NextResponse } from "next/server";

import { clearTokens, sameOrigin } from "@/lib/server/session";

export const dynamic = "force-dynamic";

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return NextResponse.json({ detail: "Cross-site request refused." }, { status: 403 });
  const res = new NextResponse(null, { status: 204 });
  clearTokens(req, res);
  return res;
}
