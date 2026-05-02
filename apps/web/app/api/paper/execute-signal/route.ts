import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

export async function POST(request: NextRequest) {
  const body = await request.json().catch(() => ({}));
  const params = new URLSearchParams({
    symbol: String(body.symbol ?? "000001.SZ"),
    period: String(body.period ?? "day"),
    strategy: String(body.strategy ?? "moving_average_cross"),
  });
  for (const key of ["breakout_lookback", "volume_multiplier", "exit_mode", "stop_loss_pct"]) {
    if (body[key] !== undefined) params.set(key, String(body[key]));
  }
  const response = await fetch(`${apiBase}/paper/execute-signal?${params.toString()}`, {
    method: "POST",
    cache: "no-store",
  });
  const data = await response.json();
  return NextResponse.json(data, { status: response.status });
}
