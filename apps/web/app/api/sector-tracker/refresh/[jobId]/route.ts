import { NextResponse } from "next/server";

const apiBase = process.env.API_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:18082";

export async function GET(_request: Request, { params }: { params: Promise<{ jobId: string }> }) {
  const { jobId } = await params;
  if (!/^[a-f0-9]{32}$/.test(jobId)) {
    return NextResponse.json({ detail: "invalid refresh job" }, { status: 400 });
  }
  try {
    const response = await fetch(`${apiBase}/sector-tracker/refresh/${jobId}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    const payload = await response.json().catch(() => ({ detail: "API返回非JSON结果" }));
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    return NextResponse.json(
      { detail: error instanceof Error ? error.message : "进度读取失败" },
      { status: 502 },
    );
  }
}
