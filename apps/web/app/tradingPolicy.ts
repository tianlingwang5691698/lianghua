export const BUY_CHASE_RISK_PCT = 0.015;

type SizingAccount = {
  cash: number;
  market_value: number;
  total_assets: number;
};

type SizingRisk = {
  max_order_quantity: number;
  max_single_position_ratio: number;
  max_total_position_ratio: number;
};

type SizingPosition = {
  market_value: number;
} | undefined;

export type SuggestedBuySizing = {
  singleLimit: number;
  suggestedAmount: number;
  suggestedQuantity: number;
};

export function computeSuggestedBuySizing(
  account: SizingAccount,
  risk: SizingRisk,
  latestPrice?: number,
  position?: SizingPosition,
): SuggestedBuySizing {
  const singleLimit = Math.max(0, account.total_assets * risk.max_single_position_ratio);
  const totalLimitLeft = Math.max(0, account.total_assets * risk.max_total_position_ratio - account.market_value);
  const singleLimitLeft = Math.max(0, singleLimit - (position?.market_value || 0));
  const maxOrderAmount = maxOrderValue(risk.max_order_quantity, latestPrice);
  const rawAmount = Math.max(0, Math.min(account.cash, singleLimitLeft, totalLimitLeft, maxOrderAmount));
  const suggestedQuantity = lotQuantity(rawAmount, latestPrice);
  return {
    singleLimit,
    suggestedAmount: suggestedQuantity * (latestPrice || 0),
    suggestedQuantity,
  };
}

function maxOrderValue(maxOrderQuantity: number, latestPrice?: number): number {
  if (!latestPrice || !Number.isFinite(latestPrice) || maxOrderQuantity <= 0) return Number.POSITIVE_INFINITY;
  return maxOrderQuantity * latestPrice;
}

function lotQuantity(amount: number, latestPrice?: number): number {
  if (!latestPrice || !Number.isFinite(latestPrice) || latestPrice <= 0) return 0;
  return Math.floor(amount / latestPrice / 100) * 100;
}
