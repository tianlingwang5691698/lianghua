import assert from "node:assert/strict";

import {
  desktopNotificationSoundsEnabled,
  playNotificationSound,
  setDesktopNotificationSoundsEnabled,
} from "./notificationSounds.ts";

const storage = new Map([["sector-alert-notifications", "on"]]);
const contexts = [];

class FakeAudioContext {
  currentTime = 0;
  destination = {};
  closed = false;

  constructor() {
    contexts.push(this);
  }

  createOscillator() {
    return {
      connect() {},
      frequency: { setValueAtTime() {} },
      start() {},
      stop() {},
      type: "sine",
    };
  }

  createGain() {
    return {
      connect() {},
      gain: {
        exponentialRampToValueAtTime() {},
        setValueAtTime() {},
      },
    };
  }

  close() {
    this.closed = true;
    return Promise.resolve();
  }
}

globalThis.window = new EventTarget();
window.localStorage = {
  getItem: (key) => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, value),
};
window.AudioContext = FakeAudioContext;
window.setTimeout = setTimeout;

assert.equal(desktopNotificationSoundsEnabled(), true, "legacy sector sound setting should migrate as enabled");

setDesktopNotificationSoundsEnabled(false);
playNotificationSound("alert");
assert.equal(contexts.length, 0, "disabled desktop sounds must block every playback entry point");

setDesktopNotificationSoundsEnabled(true);
playNotificationSound("buy");
assert.equal(contexts.length, 1, "enabled desktop sounds should allow playback");

setDesktopNotificationSoundsEnabled(false);
await Promise.resolve();
assert.equal(contexts[0].closed, true, "disabling sounds should stop active audio immediately");

console.log("notification sound tests passed");
