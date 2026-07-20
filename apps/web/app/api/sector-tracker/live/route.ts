import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";
const periods = new Set(["5m", "15m", "30m", "60m", "day", "week"]);

export async function GET(request: NextRequest) {
  const code = request.nextUrl.searchParams.get("code") ?? "";
  const period = request.nextUrl.searchParams.get("period") ?? "15m";
  const shortMa = request.nextUrl.searchParams.get("short_ma") ?? "77";
  const longMa = request.nextUrl.searchParams.get("long_ma") ?? "99";
  if (!/^(?:GLZQ[0-9A-F]+|GLBANK|BK\d{4})$/i.test(code) || !periods.has(period)) {
    return NextResponse.json({ detail: "invalid sector code" }, { status: 400 });
  }
  try {
    const response = await fetch(`${apiBase}/sector-tracker/live/${encodeURIComponent(code)}?period=${period}&short_ma=${encodeURIComponent(shortMa)}&long_ma=${encodeURIComponent(longMa)}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(9000),
    });
    const payload = await response.json().catch(() => ({ detail: "API返回非JSON结果" }));
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      { detail: error instanceof Error ? error.message : "实时行情请求失败" },
      { status: 502 },
    );
  }
}
