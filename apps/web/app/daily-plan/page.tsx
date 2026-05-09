import { DailyPlanDecisionButtons } from "../components/DailyPlanDecisionButtons";
import { DailyPlanAutoReviewButton } from "../components/DailyPlanAutoReviewButton";
import { BUY_CHASE_RISK_PCT } from "../tradingPolicy";

type RiskStatus = {
  trading_mode: string;
  live_trading_enabled: boolean;
  manual_stop: boolean;
  max_order_quantity: number;
  max_single_position_ratio: number;
  max_total_position_ratio: number;
  daily_loss_limit: number;
};

type Account = {
  cash: number;
  market_value: number;
  total_assets: number;
  unrealized_pnl: number;
};

type Position = {
  symbol: string;
  name: string;
  quantity: number;
  available_quantity: number;
  avg_cost: number;
  latest_price: number;
  market_value: number;
  unrealized_pnl: number;
  pnl_rate: number;
};

type ResearchEvent = {
  symbol: string;
  type: string;
  source: string;
  title: string;
  published_at: string;
  sentiment: number;
  impact: number;
};

type ResearchEventsResponse = {
  events: ResearchEvent[];
};

type MainWaveCandidate = {
  symbol: string;
  name: string;
  sector_code: string;
  sector_name: string;
  research_score: number;
  rating: string;
  average_return: number;
  max_drawdown: number;
  breakout_lookback: number;
  volume_multiplier: number;
  exit_mode: string;
  stop_loss_pct: number;
};

type ShortSwingCandidate = {
  symbol: string;
  name: string;
  sector_code: string;
  sector_name: string;
  signal_time: string;
  signal_price: number;
  quality_score: number;
  quality_label: string;
  research_score: number;
  rating: string;
};

type ScanResponse<T> = {
  scanned: number;
  candidates: T[];
};

type SavedPlanItem = {
  symbol: string;
  action: string;
  strategy: string;
  status: string;
  execution_status: string;
  outcome_status: string;
};

type DailyPlanSummary = {
  total: number;
  confirmed: number;
  rejected: number;
  executed: number;
  hit: number;
  miss: number;
  hit_rate: number;
};

type ElitePoolRow = {
  rank: number;
  symbol: string;
  name: string;
  sector: string;
  sector_code: string;
  is_leader: boolean;
  score: number;
  latest_close: number;
  momentum_20d: number;
  momentum_5d: number;
  volume_ratio: number;
  reasons: string[];
};

type ElitePoolResponse = {
  period: string;
  top: number;
  count: number;
  candidate_id?: string;
  applicable_pool_top?: number | null;
  label?: string;
  metrics?: {
    average_return?: number;
    win_rate?: number;
    closed_trades?: number;
    max_drawdown?: number;
    average_holding_days?: number;
  };
  rows: ElitePoolRow[];
};

type StrategySignal = {
  time: string;
  side: "buy" | "sell";
  price: number;
  quality_score?: number;
  quality_label?: string;
};

type MarketBar = {
  trade_date?: string;
  time?: string;
  close?: number;
};

type DailyPlanAction = {
  symbol: string;
  name: string;
  action: string;
  strategy: string;
  reason: string;
  period?: string;
  meta?: string[];
};

type ActionFilter = "all" | "buy" | "chase" | "watch";

const apiBase = process.env.API_BASE_URL ?? "http://localhost:8000";

async function fetchJson<T>(path: string, fallback: T, timeoutMs = 8000): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${apiBase}${path}`, { cache: "no-store", signal: controller.signal });
    if (!response.ok) return fallback;
    return (await response.json()) as T;
  } catch {
    return fallback;
  } finally {
    clearTimeout(timeout);
  }
}

function money(value: number): string {
  return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function pct(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

function tone(value: number): string {
  if (value > 0) return "upText";
  if (value < 0) return "downText";
  return "mutedText";
}

export default async function DailyPlanPage({ searchParams }: { searchParams?: Promise<Record<string, string | string[] | undefined>> }) {
  const params = await searchParams;
  const actionFilter = parseActionFilter(params?.filter);
  const [risk, account, positions, mainWave, shortSwing, elitePool, savedPlans, planSummary] = await Promise.all([
    fetchJson<RiskStatus>("/risk/status", {
      trading_mode: "paper",
      live_trading_enabled: false,
      manual_stop: false,
      max_order_quantity: 0,
      max_single_position_ratio: 0,
      max_total_position_ratio: 0,
      daily_loss_limit: 0,
    }),
    fetchJson<Account>("/paper/account", { cash: 0, market_value: 0, total_assets: 0, unrealized_pnl: 0 }),
    fetchJson<Position[]>("/paper/positions", []),
    fetchJson<ScanResponse<MainWaveCandidate>>("/research/main-wave/scan?period=day&limit=5000&min_closed_trades=1&max_symbols=12", { scanned: 0, candidates: [] }),
    fetchJson<ScanResponse<ShortSwingCandidate>>("/research/short-swing/scan?limit=5000&max_symbols=12", { scanned: 0, candidates: [] }),
    fetchJson<ElitePoolResponse>("/daily-plan/elite-pool?period=30m", { period: "30m", top: 8, count: 0, rows: [] }),
    fetchJson<SavedPlanItem[]>("/daily-plan/items", []),
    fetchJson<DailyPlanSummary>("/daily-plan/summary", { total: 0, confirmed: 0, rejected: 0, executed: 0, hit: 0, miss: 0, hit_rate: 0 }),
  ]);
  const symbols = [...new Set([
    ...positions.map((row) => row.symbol),
    ...elitePool.rows.slice(0, 3).map((row) => row.symbol),
    ...mainWave.candidates.slice(0, 3).map((row) => row.symbol),
    ...shortSwing.candidates.slice(0, 3).map((row) => row.symbol),
  ])].slice(0, 8);
  const eventGroups = await Promise.all(symbols.map(async (symbol) => ({
    symbol,
    ...(await fetchJson<ResearchEventsResponse>(`/research/events?symbol=${symbol}`, { events: [] })),
  })));
  const eliteSignalGroups = await Promise.all(elitePool.rows.map(async (row) => ({
    symbol: row.symbol,
    signals: await fetchJson<StrategySignal[]>(`/signals/status?symbol=${row.symbol}&period=30m&limit=20000&strategy=short_quick_v1`, [], 1200),
    bars: await fetchJson<MarketBar[]>(`/data/bars?symbol=${row.symbol}&period=30m&limit=1`, [], 1200),
  })));
  const eliteSignals = Object.fromEntries(eliteSignalGroups.map((row) => [row.symbol, {
    signal: row.signals.at(-1),
    latestBarTime: row.bars.at(-1)?.trade_date || row.bars.at(-1)?.time,
    latestPrice: row.bars.at(-1)?.close,
  }]));
  const latestEvents = eventGroups.flatMap((group) => group.events.map((event) => ({ ...event, symbol: group.symbol }))).slice(0, 10);
  const tomorrowActions = buildActions({ positions, mainWave: mainWave.candidates, shortSwing: shortSwing.candidates, elitePool: elitePool.rows, eliteSignals, risk, account });
  const filteredActions = filterActions(tomorrowActions, actionFilter);
  const firstBuyAction = tomorrowActions.find((row) => row.action === "30m买点待确认");
  const filterTabs = [
    { key: "all" as const, label: "全部", count: tomorrowActions.length },
    { key: "buy" as const, label: "可买入", count: tomorrowActions.filter((row) => row.action === "30m买点待确认").length },
    { key: "chase" as const, label: "追高风险", count: tomorrowActions.filter((row) => row.action === "30m追高风险").length },
    { key: "watch" as const, label: "观察", count: tomorrowActions.filter((row) => row.action.includes("观察")).length },
  ];

  return (
    <main className="dailyPlanShell">
      <section className="dailyPlanHero">
        <div>
          <p className="eyebrow">DAILY TRADING PLAN</p>
          <h1>今日复盘 / 明日计划</h1>
          <p>研究清单只做 Paper 决策辅助，不触发实盘或自动下单。</p>
        </div>
        <div className="dailyPlanStatus">
          <a href="/daily-plan/history">历史复盘</a>
          <span>模式 {risk.trading_mode}</span>
          <span>实盘 {risk.live_trading_enabled ? "ON" : "OFF"}</span>
          <span>手停 {risk.manual_stop ? "ON" : "OFF"}</span>
        </div>
      </section>

      <section className="dailyPlanCards">
        <article><span>总资产</span><strong>{money(account.total_assets)}</strong></article>
        <article><span>持仓市值</span><strong>{money(account.market_value)}</strong></article>
        <article><span>浮动盈亏</span><strong className={tone(account.unrealized_pnl)}>{money(account.unrealized_pnl)}</strong></article>
        <article><span>命中率</span><strong>{pct(planSummary.hit_rate)}</strong></article>
      </section>

      <section className="dailyPlanGrid">
        <PlanPanel title="明日操作清单" badge={`${filteredActions.length}/${tomorrowActions.length} TODO`}>
          <div className="planFilterTabs">
            {filterTabs.map((tab) => (
              <a key={tab.key} className={actionFilter === tab.key ? "active" : ""} href={actionFilterHref(tab.key)}>
                {tab.label} <span>{tab.count}</span>
              </a>
            ))}
          </div>
          {firstBuyAction ? (
            <a className="planFocusLink" href={tradingHref(firstBuyAction, true)}>
              聚焦首个买点：{firstBuyAction.symbol} {firstBuyAction.name}
            </a>
          ) : null}
          {filteredActions.map((row) => (
            <div key={`${row.symbol}-${row.action}-${row.strategy}-${row.period || "day"}`} className="planActionBlock">
              <a className="planActionRow" href={tradingHref(row)}>
                <strong>{row.action}</strong><span>{row.symbol} {row.name}</span><em>{row.reason}</em>
              </a>
              {row.meta?.length ? (
                <div className="planActionMeta">
                  {row.meta.map((item) => <span key={`${row.symbol}-${row.action}-${item}`}>{item}</span>)}
                </div>
              ) : null}
              <DailyPlanDecisionButtons item={row} initialState={planState(savedPlans, row)} />
            </div>
          ))}
          {filteredActions.length === 0 && <p className="planEmpty">当前过滤下暂无动作。</p>}
        </PlanPanel>

        <PlanPanel title="计划复盘统计" badge={`${planSummary.total} ITEMS`}>
          <DailyPlanAutoReviewButton />
          <div className="planReviewStats">
            <span>确认 <strong>{planSummary.confirmed}</strong></span>
            <span>驳回 <strong>{planSummary.rejected}</strong></span>
            <span>执行 <strong>{planSummary.executed}</strong></span>
            <span>命中 <strong className="upText">{planSummary.hit}</strong></span>
            <span>未中 <strong className="downText">{planSummary.miss}</strong></span>
            <span>命中率 <strong>{pct(planSummary.hit_rate)}</strong></span>
          </div>
        </PlanPanel>

        <PlanPanel title="持仓复盘" badge={`${positions.length} POS`}>
          {positions.map((row) => (
            <a key={row.symbol} className="planTableRow" href={`/trading?symbol=${row.symbol}&period=day&strategy=main_wave_trend_v2`}>
              <strong>{row.symbol}</strong><span>{row.name}</span><em>{row.quantity}</em><b className={tone(row.pnl_rate)}>{pct(row.pnl_rate)}</b>
            </a>
          ))}
          {positions.length === 0 && <p className="planEmpty">暂无 Paper 持仓。</p>}
        </PlanPanel>

        <PlanPanel title={elitePool.label || "30m 5%候选适用池"} badge={`${elitePool.count}/${elitePool.top}`}>
          <p className="planEmpty">
            候选 {elitePool.candidate_id || "research"} / 收益 {pct(elitePool.metrics?.average_return || 0)} / 胜率 {pct(elitePool.metrics?.win_rate || 0)}
          </p>
          {elitePool.rows.map((row) => (
            <a key={row.symbol} className="elitePoolRow" href={`/trading?symbol=${row.symbol}&period=30m&strategy=short_quick_v1&scan=1`}>
              <strong>#{row.rank} {row.symbol}</strong>
              <span>{row.name} {row.is_leader ? "龙头" : row.sector}</span>
              <em>{row.reasons.join(" / ")}</em>
              <b>{row.score.toFixed(1)}</b>
            </a>
          ))}
          {elitePool.rows.length === 0 && <p className="planEmpty">暂无 elite 候选池。</p>}
        </PlanPanel>

        <PlanPanel title="主升浪研究选股" badge={`${mainWave.candidates.length}/${mainWave.scanned}`}>
          {mainWave.candidates.slice(0, 8).map((row) => (
            <a key={row.symbol} className="planTableRow" href={`/trading?symbol=${row.symbol}&period=day&strategy=main_wave_trend_v2&scan=1&breakout_lookback=${row.breakout_lookback}&volume_multiplier=${row.volume_multiplier}&exit_mode=${row.exit_mode}&stop_loss_pct=${row.stop_loss_pct}`}>
              <strong>{row.symbol}</strong><span>{row.name}</span><em>{row.rating}</em><b>{row.research_score.toFixed(1)}</b>
            </a>
          ))}
          {mainWave.candidates.length === 0 && <p className="planEmpty">暂无主升浪候选。</p>}
        </PlanPanel>

        <PlanPanel title="短线每日选股" badge={`${shortSwing.candidates.length}/${shortSwing.scanned}`}>
          {shortSwing.candidates.slice(0, 8).map((row) => (
            <a key={`${row.symbol}-${row.signal_time}`} className="planTableRow" href={`/trading?symbol=${row.symbol}&period=day&strategy=short_swing_1_2d&scan=1`}>
              <strong>{row.symbol}</strong><span>{row.name}</span><em>{row.quality_label}</em><b>{row.quality_score.toFixed(1)}</b>
            </a>
          ))}
          {shortSwing.candidates.length === 0 && <p className="planEmpty">暂无当日短线候选。</p>}
        </PlanPanel>

        <PlanPanel title="新闻 / 公告提醒" badge={`${latestEvents.length} EVENTS`} wide>
          {latestEvents.map((row) => (
            <a key={`${row.symbol}-${row.type}-${row.published_at}-${row.title}`} className="eventRow" href={`/trading?symbol=${row.symbol}&period=day&strategy=main_wave_trend_v2`}>
              <strong>{row.symbol}</strong><span>{row.published_at} {row.type === "notice" ? "公告" : "新闻"}</span><em>{row.title}</em>
            </a>
          ))}
          {latestEvents.length === 0 && <p className="planEmpty">暂无缓存新闻/公告。</p>}
        </PlanPanel>
      </section>
    </main>
  );
}

function parseActionFilter(value?: string | string[]): ActionFilter {
  const raw = Array.isArray(value) ? value[0] : value;
  return raw === "buy" || raw === "chase" || raw === "watch" ? raw : "all";
}

function actionFilterHref(filter: ActionFilter): string {
  return filter === "all" ? "/daily-plan" : `/daily-plan?filter=${filter}`;
}

function filterActions(rows: DailyPlanAction[], filter: ActionFilter): DailyPlanAction[] {
  if (filter === "buy") return rows.filter((row) => row.action === "30m买点待确认");
  if (filter === "chase") return rows.filter((row) => row.action === "30m追高风险");
  if (filter === "watch") return rows.filter((row) => row.action.includes("观察"));
  return rows;
}

function tradingHref(row: DailyPlanAction, focus = false): string {
  const params = new URLSearchParams({
    symbol: row.symbol,
    period: row.period || "day",
    strategy: row.strategy,
    scan: "1",
  });
  if (focus) params.set("focus", "buy");
  return `/trading?${params.toString()}`;
}

function PlanPanel({ title, badge, wide, children }: { title: string; badge: string; wide?: boolean; children: React.ReactNode }) {
  return (
    <section className={wide ? "planPanel wide" : "planPanel"}>
      <div className="planPanelTitle"><h2>{title}</h2><span>{badge}</span></div>
      {children}
    </section>
  );
}

function buildActions({ positions, mainWave, shortSwing, elitePool, eliteSignals, risk, account }: { positions: Position[]; mainWave: MainWaveCandidate[]; shortSwing: ShortSwingCandidate[]; elitePool: ElitePoolRow[]; eliteSignals: Record<string, { signal?: StrategySignal; latestBarTime?: string; latestPrice?: number } | undefined>; risk: RiskStatus; account: Account }): DailyPlanAction[] {
  if (risk.manual_stop) {
    return [{ symbol: "RISK", name: "风控", action: "禁止开仓", strategy: "main_wave_trend_v2", reason: "手动停止已开启" }];
  }
  const rows: DailyPlanAction[] = [];
  const eliteTriggered: DailyPlanAction[] = [];
  const eliteChaseRisk: DailyPlanAction[] = [];
  const eliteWatch: DailyPlanAction[] = [];
  for (const row of positions) {
    rows.push({ symbol: row.symbol, name: row.name, action: row.pnl_rate < -risk.daily_loss_limit ? "检查止损" : "持仓复盘", strategy: "main_wave_trend_v2", reason: row.pnl_rate < -risk.daily_loss_limit ? `浮亏 ${pct(row.pnl_rate)}` : `浮盈亏 ${pct(row.pnl_rate)}` });
  }
  for (const row of elitePool.slice(0, 8)) {
    const latest = eliteSignals[row.symbol];
    const latestSignal = latest?.signal;
    const hasFreshBuyTrigger = latestSignal?.side === "buy" && sameBarTime(latestSignal.time, latest?.latestBarTime);
    const latestPrice = latest?.latestPrice;
    const deviation = hasFreshBuyTrigger ? priceDeviationValue(latestSignal.price, latestPrice) : null;
    const hasChaseRisk = deviation !== null && deviation > BUY_CHASE_RISK_PCT;
    const action = {
      symbol: row.symbol,
      name: row.name,
      action: hasFreshBuyTrigger ? (hasChaseRisk ? "30m追高风险" : "30m买点待确认") : "30m精英池观察",
      strategy: "short_quick_v1",
      period: "30m",
      reason: hasFreshBuyTrigger
        ? `触发 ${latestSignal.time} ${latestSignal.price.toFixed(2)} / 最新 ${formatPrice(latestPrice)} / 偏离 ${formatDeviation(deviation)}${hasChaseRisk ? " / 追高风险" : ""}`
        : `Top${row.rank} ${row.reasons.join(" / ") || "强度池"}`,
      meta: hasFreshBuyTrigger ? riskSummaryParts(row.symbol, positions, account, risk, latestPrice) : undefined,
    };
    if (hasChaseRisk) eliteChaseRisk.push(action);
    else if (hasFreshBuyTrigger) eliteTriggered.push(action);
    else eliteWatch.push(action);
  }
  for (const row of mainWave.slice(0, 3)) rows.push({ symbol: row.symbol, name: row.name, action: "主升浪观察", strategy: "main_wave_trend_v2", reason: `${row.rating} ${row.research_score.toFixed(1)}` });
  for (const row of shortSwing.slice(0, 3)) rows.push({ symbol: row.symbol, name: row.name, action: "短线观察", strategy: "short_swing_1_2d", reason: `${row.quality_label} ${row.quality_score.toFixed(1)}` });
  return [...eliteTriggered, ...eliteChaseRisk, ...rows, ...eliteWatch].slice(0, 12);
}

function sameBarTime(signalTime?: string, barTime?: string): boolean {
  return Boolean(signalTime && barTime && signalTime === barTime);
}

function formatPrice(value?: number): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(2) : "--";
}

function priceDeviationValue(signalPrice: number, latestPrice?: number): number | null {
  if (!latestPrice || !Number.isFinite(latestPrice) || !signalPrice) return null;
  return latestPrice / signalPrice - 1;
}

function formatDeviation(value: number | null): string {
  return value === null ? "--" : pct(value);
}

function riskSummaryParts(symbol: string, positions: Position[], account: Account, risk: RiskStatus, latestPrice?: number): string[] {
  const held = positions.find((row) => row.symbol === symbol);
  const singleLimit = account.total_assets * risk.max_single_position_ratio;
  const totalLimitLeft = Math.max(0, account.total_assets * risk.max_total_position_ratio - account.market_value);
  const singleLimitLeft = Math.max(0, singleLimit - (held?.market_value || 0));
  const suggestedAmount = Math.max(0, Math.min(account.cash, singleLimitLeft, totalLimitLeft, maxOrderValue(risk, latestPrice)));
  const suggestedQuantity = lotQuantity(suggestedAmount, latestPrice);
  return [
    `可用 ${money(account.cash)}`,
    `单票上限 ${money(singleLimit)}`,
    `建议 ${money(suggestedQuantity * (latestPrice || 0))}`,
    `股数 ${suggestedQuantity}`,
    held ? `已持仓 ${held.quantity}` : "无持仓",
  ];
}

function maxOrderValue(risk: RiskStatus, latestPrice?: number): number {
  if (!latestPrice || !Number.isFinite(latestPrice) || risk.max_order_quantity <= 0) return Number.POSITIVE_INFINITY;
  return risk.max_order_quantity * latestPrice;
}

function lotQuantity(amount: number, latestPrice?: number): number {
  if (!latestPrice || !Number.isFinite(latestPrice) || latestPrice <= 0) return 0;
  return Math.floor(amount / latestPrice / 100) * 100;
}

function planState(savedPlans: SavedPlanItem[], row: { symbol: string; action: string; strategy: string }): SavedPlanItem | undefined {
  return savedPlans.find((item) => item.symbol === row.symbol && item.action === row.action && item.strategy === row.strategy);
}
