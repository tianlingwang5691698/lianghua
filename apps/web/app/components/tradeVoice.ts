export type TradeVoicePayload = {
  kind: "buy_near" | "buy" | "sell_near" | "sell";
  board_name: string;
  stock_name: string;
  price?: number | null;
  event_time?: string;
  period?: string;
  ma_window?: number | null;
  distance_pct?: number | null;
};

let queue = Promise.resolve();
let generation = 0;
let currentAudio: HTMLAudioElement | null = null;
let currentController: AbortController | null = null;
const DESKTOP_NOTIFICATION_STORAGE_KEY = "desktop-notification-sounds";
const LEGACY_NOTIFICATION_KEYS = ["paper-auto-notifications", "sector-alert-notifications"];

export function enqueueTradeVoice(payload: TradeVoicePayload): void {
  if (!tradeVoiceEnabled()) return;
  const queuedGeneration = generation;
  queue = queue.catch(() => undefined).then(() => playTradeVoice(payload, queuedGeneration));
}

export function stopTradeVoice(): void {
  generation += 1;
  currentController?.abort();
  currentController = null;
  currentAudio?.pause();
  currentAudio = null;
}

async function playTradeVoice(payload: TradeVoicePayload, queuedGeneration: number): Promise<void> {
  if (queuedGeneration !== generation || !tradeVoiceEnabled()) return;
  const controller = new AbortController();
  currentController = controller;
  try {
    const response = await fetch("/api/sector-tracker/voice", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok || queuedGeneration !== generation) return;
    const url = URL.createObjectURL(await response.blob());
    try {
      const audio = new Audio(url);
      currentAudio = audio;
      await new Promise<void>((resolve) => {
        audio.addEventListener("ended", () => resolve(), { once: true });
        audio.addEventListener("error", () => resolve(), { once: true });
        void audio.play().catch(() => resolve());
      });
    } finally {
      URL.revokeObjectURL(url);
      currentAudio = null;
    }
  } catch (error) {
    if (!(error instanceof DOMException && error.name === "AbortError")) console.warn("trade voice failed", error);
  } finally {
    if (currentController === controller) currentController = null;
  }
}

function tradeVoiceEnabled(): boolean {
  const stored = window.localStorage.getItem(DESKTOP_NOTIFICATION_STORAGE_KEY);
  if (stored !== null) return stored === "on";
  return LEGACY_NOTIFICATION_KEYS.some((key) => window.localStorage.getItem(key) === "on");
}
