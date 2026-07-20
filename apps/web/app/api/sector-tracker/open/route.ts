import { NextRequest, NextResponse } from "next/server";
import { syncBarLimit } from "../../../sector-tracker/syncBudget";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";
const periods = new Set(["5m", "15m", "30m", "60m", "day", "week"]);

export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get("code") ?? "";
  const target = request.nextUrl.searchParams.get("target") ?? "/sector-tracker";
  if (!/^(?:GLZQ[0-9A-F]+|GLBANK|BK\d{4})$/i.test(code) || !target.startsWith("/sector-tracker")) {
    return NextResponse.json({ detail: "invalid sector selection" }, { status: 400 });
  }
  try {
    const period = new URL(target, request.nextUrl.origin).searchParams.get("period") ?? "15m";
    const longMa = Number(new URL(target, request.nextUrl.origin).searchParams.get("long_ma") ?? "99");
    const normalizedPeriod = periods.has(period) ? period : "15m";
    await fetch(`${apiBase}/sector-tracker/select`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        allow_network: true,
        code,
        period: normalizedPeriod,
        bar_limit: syncBarLimit(normalizedPeriod, Number.isFinite(longMa) ? longMa : 99),
        max_member_bars: 60,
      }),
      cache: "no-store",
      signal: AbortSignal.timeout(45000),
    });
  } catch {
    // Navigation still succeeds with the last usable local cache.
  }
  const referer = request.headers.get("referer");
  const origin = referer ? new URL(referer).origin : request.nextUrl.origin;
  return NextResponse.redirect(new URL(target, origin));
}
