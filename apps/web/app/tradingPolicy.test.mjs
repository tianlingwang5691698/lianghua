import assert from "node:assert/strict";

import { BUY_CHASE_RISK_PCT } from "./tradingPolicy.ts";

assert.equal(BUY_CHASE_RISK_PCT, 0.015, "buy chase-risk threshold should remain 1.5%");

console.log("trading policy tests passed");
