export type NotificationSound = "buy" | "sell" | "alert";

const DESKTOP_NOTIFICATION_STORAGE_KEY = "desktop-notification-sounds";
const DESKTOP_NOTIFICATION_EVENT = "desktop-notification-sounds-change";
const LEGACY_NOTIFICATION_KEYS = ["paper-auto-notifications", "sector-alert-notifications"];
const activeContexts = new Set<AudioContext>();

type TonePattern = {
  frequencies: number[];
  interval: number;
  duration: number;
  volume: number;
  wave: OscillatorType;
};

const SOUND_PATTERNS: Record<NotificationSound, TonePattern> = {
  buy: {
    frequencies: [523.25, 659.25, 783.99, 1046.5],
    interval: 0.085,
    duration: 0.16,
    volume: 0.09,
    wave: "triangle",
  },
  sell: {
    frequencies: [493.88, 392, 311.13, 196],
    interval: 0.13,
    duration: 0.22,
    volume: 0.1,
    wave: "sine",
  },
  alert: {
    frequencies: [783.99, 1046.5, 880, 1174.66],
    interval: 0.075,
    duration: 0.12,
    volume: 0.075,
    wave: "square",
  },
};

export function playNotificationSound(kind: NotificationSound) {
  if (!desktopNotificationSoundsEnabled()) return;
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) return;
  const context = new AudioContextClass();
  activeContexts.add(context);
  const pattern = SOUND_PATTERNS[kind];
  const start = context.currentTime + 0.02;

  pattern.frequencies.forEach((frequency, index) => {
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    const toneStart = start + index * pattern.interval;
    const toneEnd = toneStart + pattern.duration;
    oscillator.frequency.setValueAtTime(frequency, toneStart);
    oscillator.type = pattern.wave;
    gain.gain.setValueAtTime(0.0001, toneStart);
    gain.gain.exponentialRampToValueAtTime(pattern.volume, toneStart + 0.018);
    gain.gain.exponentialRampToValueAtTime(0.0001, toneEnd);
    oscillator.connect(gain);
    gain.connect(context.destination);
    oscillator.start(toneStart);
    oscillator.stop(toneEnd);
  });

  const totalDuration = pattern.interval * (pattern.frequencies.length - 1) + pattern.duration;
  window.setTimeout(() => {
    activeContexts.delete(context);
    void context.close().catch(() => undefined);
  }, (totalDuration + 0.25) * 1000);
}

export function desktopNotificationSoundsEnabled(): boolean {
  const stored = window.localStorage.getItem(DESKTOP_NOTIFICATION_STORAGE_KEY);
  if (stored !== null) return stored === "on";
  return LEGACY_NOTIFICATION_KEYS.some((key) => window.localStorage.getItem(key) === "on");
}

export function setDesktopNotificationSoundsEnabled(enabled: boolean): void {
  const value = enabled ? "on" : "off";
  window.localStorage.setItem(DESKTOP_NOTIFICATION_STORAGE_KEY, value);
  LEGACY_NOTIFICATION_KEYS.forEach((key) => window.localStorage.setItem(key, value));
  if (!enabled) stopNotificationSounds();
  window.dispatchEvent(new CustomEvent(DESKTOP_NOTIFICATION_EVENT, { detail: enabled }));
}

export function subscribeDesktopNotificationSounds(listener: (enabled: boolean) => void): () => void {
  const update = () => listener(desktopNotificationSoundsEnabled());
  const updateFromStorage = (event: StorageEvent) => {
    if (event.key === DESKTOP_NOTIFICATION_STORAGE_KEY || LEGACY_NOTIFICATION_KEYS.includes(event.key ?? "")) update();
  };
  update();
  window.addEventListener(DESKTOP_NOTIFICATION_EVENT, update);
  window.addEventListener("storage", updateFromStorage);
  return () => {
    window.removeEventListener(DESKTOP_NOTIFICATION_EVENT, update);
    window.removeEventListener("storage", updateFromStorage);
  };
}

function stopNotificationSounds(): void {
  activeContexts.forEach((context) => void context.close().catch(() => undefined));
  activeContexts.clear();
}

declare global {
  interface Window {
    webkitAudioContext?: typeof AudioContext;
  }
}
