import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

export async function POST(request: NextRequest) {
  const body = await request.json();
  const response = await fetch(`${apiBase}/paper/auto/control`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  const data = await response.json();
  return NextResponse.json(data, { status: response.status });
}
