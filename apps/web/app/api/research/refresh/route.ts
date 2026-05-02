import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";

export async function POST(request: NextRequest) {
  const body = await request.json().catch(() => ({}));
  const symbol = typeof body.symbol === "string" ? body.symbol : "000001.SZ";
  try {
    const response = await fetch(`${apiBase}/research/refresh?symbol=${encodeURIComponent(symbol)}`, {
      cache: "no-store",
      method: "POST",
    });
    const payload = await response.json();
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      {
        symbol,
        enabled: true,
        fetch_enabled: true,
        status: "failed",
        message: error instanceof Error ? error.message : "research refresh failed",
      },
      { status: 502 },
    );
  }
}
