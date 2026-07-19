const periodBarLimits: Record<string, number> = {
  "5m": 600,
  "15m": 480,
  "30m": 360,
  "60m": 300,
  day: 250,
};

export function syncBarLimit(period: string, longMa: number): number {
  return Math.max(periodBarLimits[period] ?? 480, longMa + 100);
}
