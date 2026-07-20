const periodBarLimits: Record<string, number> = {
  "5m": 600,
  "15m": 480,
  "30m": 360,
  "60m": 300,
  day: 250,
  week: 250,
};

const periodVisibleBars: Record<string, number> = {
  "5m": 96,
  "15m": 80,
  "30m": 72,
  "60m": 64,
  day: 80,
  week: 80,
};

export function syncBarLimit(period: string, longMa: number): number {
  return Math.max(periodBarLimits[period] ?? 480, longMa + 100);
}

export function chartVisibleBarCount(period: string): number {
  return periodVisibleBars[period] ?? 80;
}
