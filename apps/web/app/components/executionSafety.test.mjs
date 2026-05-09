import assert from "node:assert/strict";

import { shouldBlockPaperExecutionForChaseRisk } from "./executionSafety.ts";

assert.equal(
  shouldBlockPaperExecutionForChaseRisk({ chaseRisk: true }, { side: "buy" }),
  true,
  "chase-risk buy should hide the paper execution button",
);

assert.equal(
  shouldBlockPaperExecutionForChaseRisk({ chaseRisk: true }, { side: "sell" }),
  false,
  "sell signals should not be blocked by buy chase-risk state",
);

assert.equal(
  shouldBlockPaperExecutionForChaseRisk({ chaseRisk: false }, { side: "buy" }),
  false,
  "clean buy signals should keep the paper execution button available",
);

assert.equal(
  shouldBlockPaperExecutionForChaseRisk(null, { side: "buy" }),
  false,
  "missing buy checklist should not block execution",
);

console.log("execution safety tests passed");
