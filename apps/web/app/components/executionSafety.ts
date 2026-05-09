export type BuyChecklistSafetyState = {
  chaseRisk: boolean;
} | null;

export type LatestSignalSafetyState = {
  side: "buy" | "sell" | string;
} | undefined;

export function shouldBlockPaperExecutionForChaseRisk(
  checklist: BuyChecklistSafetyState,
  latestSignal: LatestSignalSafetyState,
): boolean {
  return Boolean(checklist?.chaseRisk && latestSignal?.side === "buy");
}
