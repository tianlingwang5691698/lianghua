"use client";

import { useEffect, useState } from "react";

export type EmotionPilot = {
  available: boolean;
  research_only: boolean;
  symbol: string;
  name: string;
  unavailable_reason?: string;
  as_of?: string | null;
  latest_price: number;
  change_pct?: number | null;
  panic_score: number;
  euphoria_score: number;
  emotion_label: string;
  panic_easing: boolean;
  support_zone: { lower: number; upper: number };
  buy: {
    label: string;
    trigger_price: number;
    risk_price: number;
    reasons: string[];
  };
  sell: {
    label: string;
    nearest_resistance?: number | null;
    reasons: string[];
  };
  rebound_levels: { ratio: number; price: number; action: string; distance_pct?: number | null }[];
  period_states: { "5m": string; "15m": string };
};

export function EmotionPilotPanel({ initial, name, symbol }: { initial: EmotionPilot | null; name: string; symbol: string }) {
  const [pilot, setPilot] = useState<EmotionPilot | null>(initial);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const response = await fetch(`/api/sector-tracker/emotion-pilot?symbol=${encodeURIComponent(symbol)}&name=${encodeURIComponent(name)}`, { cache: "no-store" });
        if (!response.ok) return;
        const payload = await response.json() as EmotionPilot;
        if (active) setPilot(payload);
      } catch {
        // Keep the last research snapshot visible during transient quote failures.
      }
    };
    const timer = window.setInterval(refresh, 5000);
    refresh();
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [name, symbol]);

  if (!pilot?.available) return <section className="sectorEmotionPilot">
    <div className="panelTitle">
      <h2>{name} 情绪量化分析</h2>
      <span>研究预警 · 不进入自动交易 · {pilot?.unavailable_reason ?? "正在读取缓存"}</span>
    </div>
  </section>;

  return <section className="sectorEmotionPilot">
    <div className="panelTitle">
      <h2>{pilot.name || name} 情绪量化分析</h2>
      <span>研究预警 · 不进入自动交易 · {eventTime(pilot.as_of)}</span>
    </div>
    <div className="emotionPilotBody">
      <div className="emotionPilotScores">
        <span><small>现价</small><strong>{price(pilot.latest_price)}</strong><em>{signed(pilot.change_pct)}</em></span>
        <span><small>恐慌分</small><strong>{pilot.panic_score.toFixed(1)}</strong><em>{pilot.emotion_label}</em></span>
        <span><small>亢奋分</small><strong>{pilot.euphoria_score.toFixed(1)}</strong><em>{pilot.panic_easing ? "恐慌正在衰竭" : "恐慌尚未衰竭"}</em></span>
        <span><small>双周期状态</small><strong>{periodState(pilot.period_states)}</strong><em>完成K线</em></span>
      </div>
      <div className="emotionPilotDecision buy">
        <small>反弹买入观察</small>
        <strong>{pilot.buy.label}</strong>
        <span>观察区 {price(pilot.support_zone.lower)}-{price(pilot.support_zone.upper)} · 15m触发 {price(pilot.buy.trigger_price)} · 风险位 {price(pilot.buy.risk_price)}</span>
        <em>{pilot.buy.reasons.join(" · ")}</em>
      </div>
      <div className="emotionPilotDecision sell">
        <small>情绪止盈观察</small>
        <strong>{pilot.sell.label}</strong>
        <span>下一压力 {price(pilot.sell.nearest_resistance)} · 到位后等待15m滞涨确认</span>
        <em>{pilot.sell.reasons.join(" · ")}</em>
      </div>
      <div className="emotionPilotLevels">
        {pilot.rebound_levels.map((level) => <span key={level.ratio}>
          <small>反弹{(level.ratio * 100).toFixed(1)}%</small>
          <strong>{price(level.price)}</strong>
          <em>{level.action} · 距离{signed(level.distance_pct)}</em>
        </span>)}
      </div>
    </div>
  </section>;
}

function periodState(states: EmotionPilot["period_states"]): string {
  const label = (value: string) => value === "above_both" ? "双线上" : value === "below_both" ? "双线下" : value === "mixed" ? "双线间" : "待缓存";
  return `5m ${label(states["5m"])} · 15m ${label(states["15m"])}`;
}

function eventTime(value: string | null | undefined): string {
  return value ? value.slice(0, 16).replace("T", " ") : "缓存行情";
}

function price(value: number | null | undefined): string {
  return value == null ? "--" : value.toFixed(2);
}

function signed(value: number | null | undefined): string {
  if (value == null) return "--";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;
}
