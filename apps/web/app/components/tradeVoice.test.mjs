import assert from "node:assert/strict";

import { setDesktopNotificationSoundsEnabled } from "./notificationSounds.ts";
import { enqueueTradeVoice, stopTradeVoice } from "./tradeVoice.ts";

const storage = new Map();
const requests = [];

globalThis.window = new EventTarget();
window.localStorage = {
  getItem: (key) => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, value),
};
window.AudioContext = class { close() { return Promise.resolve(); } };
globalThis.fetch = async (_url, options) => {
  requests.push(JSON.parse(options.body));
  return { ok: true, blob: async () => new Blob(["wav"]) };
};
globalThis.URL.createObjectURL = () => "blob:test";
globalThis.URL.revokeObjectURL = () => {};
globalThis.Audio = class extends EventTarget {
  pause() {}
  play() {
    queueMicrotask(() => this.dispatchEvent(new Event("ended")));
    return Promise.resolve();
  }
};

setDesktopNotificationSoundsEnabled(true);
enqueueTradeVoice({ kind: "buy_near", board_name: "光模块", stock_name: "中际旭创" });
enqueueTradeVoice({ kind: "buy", board_name: "光模块", stock_name: "中际旭创", price: 128.36 });
await new Promise((resolve) => setTimeout(resolve, 30));

assert.deepEqual(requests.map((row) => row.kind), ["buy_near", "buy"], "voice alerts should play in order");

setDesktopNotificationSoundsEnabled(false);
stopTradeVoice();
enqueueTradeVoice({ kind: "sell", board_name: "光模块", stock_name: "中际旭创" });
await new Promise((resolve) => setTimeout(resolve, 10));

assert.equal(requests.length, 2, "disabled voice alerts must not enqueue new requests");
console.log("trade voice tests passed");
