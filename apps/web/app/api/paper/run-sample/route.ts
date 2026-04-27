import { NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:18082";

export async function POST() {
  const response = await fetch(`${apiBase}/paper/run-sample`, { method: "POST", cache: "no-store" });
  const data = await response.json();
  return NextResponse.json(data, { status: response.status });
}
