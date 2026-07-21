import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";

export async function GET(request: NextRequest) {
  try {
    const symbol = request.nextUrl.searchParams.get("symbol") ?? "";
    const name = request.nextUrl.searchParams.get("name") ?? "";
    const response = await fetch(`${apiBase}/sector-tracker/emotion-pilot/${encodeURIComponent(symbol)}?name=${encodeURIComponent(name)}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    const payload = await response.json().catch(() => ({ detail: "API返回非JSON结果" }));
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      { detail: error instanceof Error ? error.message : "情绪分析请求失败" },
      { status: 502 },
    );
  }
}
