import { NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

export async function GET() {
  try {
    const response = await fetch(`${apiBase}/data/status`, { cache: "no-store" });
    const data = await response.json().catch(() => ({ detail: "api returned non-json response" }));
    return NextResponse.json(data, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      { detail: error instanceof Error ? error.message : "data status request failed" },
      { status: 502 },
    );
  }
}
