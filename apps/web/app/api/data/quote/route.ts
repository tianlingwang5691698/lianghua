import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";

export async function GET(request: NextRequest) {
  const symbol = request.nextUrl.searchParams.get("symbol") ?? "000001.SZ";
  const live = request.nextUrl.searchParams.get("live") ?? "false";
  try {
    const response = await fetch(`${apiBase}/data/quote?symbol=${encodeURIComponent(symbol)}&live=${encodeURIComponent(live)}`, {
      cache: "no-store",
    });
    const payload = await response.json();
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      {
        symbol,
        live_attempted: live === "true",
        live_ok: false,
        source: "none",
        message: error instanceof Error ? error.message : "quote request failed",
      },
      { status: 502 },
    );
  }
}
