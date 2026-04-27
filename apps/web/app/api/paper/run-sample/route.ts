import { NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? "http://localhost:8000";

export async function POST() {
  const response = await fetch(`${apiBase}/paper/run-sample`, { method: "POST", cache: "no-store" });
  const data = await response.json();
  return NextResponse.json(data, { status: response.status });
}
