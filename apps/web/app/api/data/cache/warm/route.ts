import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

export async function POST(request: NextRequest) {
  const body = await request.json().catch(() => ({}));
  try {
    const response = await fetch(`${apiBase}/data/cache/warm`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
    const data = await response.json().catch(() => ({ detail: "api returned non-json response" }));
    return NextResponse.json(data, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      {
        detail: {
          status: "failed",
          provider: body.provider ?? "unknown",
          symbol: body.symbol ?? "unknown",
          error_type: error instanceof Error ? error.name : "Error",
          message: error instanceof Error ? error.message : "cache warm request failed",
        },
      },
      { status: 502 },
    );
  }
}
