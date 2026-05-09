import assert from "node:assert/strict";

import { BUY_CHASE_RISK_PCT, computeSuggestedBuySizing } from "./tradingPolicy.ts";

assert.equal(BUY_CHASE_RISK_PCT, 0.015, "buy chase-risk threshold should remain 1.5%");

const baseAccount = { cash: 50000, market_value: 20000, total_assets: 100000 };
const baseRisk = { max_order_quantity: 10000, max_single_position_ratio: 0.2, max_total_position_ratio: 0.8 };

assert.deepEqual(
  computeSuggestedBuySizing(baseAccount, baseRisk, 12),
  { singleLimit: 20000, suggestedAmount: 19200, suggestedQuantity: 1600 },
  "sizing should use the tightest cash/risk cap and round down to 100-share lots",
);

assert.deepEqual(
  computeSuggestedBuySizing(baseAccount, baseRisk, 12, { market_value: 15000 }),
  { singleLimit: 20000, suggestedAmount: 4800, suggestedQuantity: 400 },
  "existing holding value should reduce single-symbol capacity",
);

assert.deepEqual(
  computeSuggestedBuySizing(baseAccount, { ...baseRisk, max_order_quantity: 300 }, 12),
  { singleLimit: 20000, suggestedAmount: 3600, suggestedQuantity: 300 },
  "max order quantity should cap suggested quantity",
);

assert.deepEqual(
  computeSuggestedBuySizing(baseAccount, baseRisk),
  { singleLimit: 20000, suggestedAmount: 0, suggestedQuantity: 0 },
  "missing latest price should return zero suggested buy size",
);

console.log("trading policy tests passed");
