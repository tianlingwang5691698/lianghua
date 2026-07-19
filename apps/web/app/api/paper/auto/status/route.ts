import { NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

export async function GET() {
  try {
    const response = await fetch(`${apiBase}/paper/auto/status`, {
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    });
    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      { detail: error instanceof Error ? error.message : "自动交易状态请求失败" },
      { status: 502 },
    );
  }
}
