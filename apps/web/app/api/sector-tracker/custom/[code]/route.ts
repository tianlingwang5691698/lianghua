import { NextRequest, NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";

export async function DELETE(_request: NextRequest, { params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  if (!/^BK\d{4}$/i.test(code)) {
    return NextResponse.json({ detail: "invalid custom sector code" }, { status: 400 });
  }
  try {
    const response = await fetch(`${apiBase}/sector-tracker/custom/${encodeURIComponent(code)}`, {
      method: "DELETE",
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    const payload = await response.json().catch(() => ({ detail: "API返回非JSON结果" }));
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      { detail: error instanceof Error ? error.message : "板块移除失败" },
      { status: 502 },
    );
  }
}
