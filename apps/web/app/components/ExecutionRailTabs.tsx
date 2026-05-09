"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { ExecuteSignalButton } from "./ExecuteSignalButton";
import { ManualStopButton } from "./ManualStopButton";
import { shouldBlockPaperExecutionForChaseRisk } from "./executionSafety";

type RiskStatus = {
  live_trading_enabled: boolean;
  manual_stop: boolean;
  max_order_quantity: number;
  max_single_position_ratio: number;
  max_total_position_ratio: number;
  daily_loss_limit: number;
};

type StrategySignal = {
  time: string;
  side: "buy" | "sell";
  price: number;
  quality_score?: number;
  quality_label?: string;
  execution_status?: "pending" | "executed" | "risk_rejected" | string;
};

type PeriodSignalSummary = {
  period: string;
  label: string;
  signals: StrategySignal[];
  performance: SignalPerformance;
};

type SignalPerformance = {
  closed_trades: number;
  open_trades: number;
  ignored_sells: number;
  win_rate: number;
  average_return: number;
  profit_factor: number;
  max_drawdown: number;
  average_holding_signals: number;
  average_holding_days?: number;
  equity_curve: EquityPoint[];
  trades: SignalTrade[];
};

type EquityPoint = {
  time: string;
  equity: number;
  drawdown: number;
  return_rate: number;
};

type SignalTrade = {
  entry_time: string;
  exit_time: string;
  entry_price: number;
  exit_price: number;
  return_rate: number;
  holding_signals: number;
  holding_days?: number;
  entry_reason: string;
  exit_reason: string;
};

type MainWaveOptimizationRow = {
  breakout_lookback: number;
  volume_multiplier: number;
  exit_mode: string;
  stop_loss_pct: number;
  signal_count: number;
  closed_trades: number;
  eligible: boolean;
  candidate: boolean;
  win_rate: number;
  average_return: number;
  profit_factor: number;
  max_drawdown: number;
  score: number;
};

type MainWaveScanRow = MainWaveOptimizationRow & {
  symbol: string;
  name: string;
  sector_id: string;
  sector_name: string;
  sector_code: string;
  period: string;
  research_score?: number;
  rating?: string;
  components?: ResearchScore["components"];
  news_count?: number;
  notice_count?: number;
  sort_reason: string;
};

type ShortSwingScanRow = {
  symbol: string;
  name: string;
  period: string;
  sector_code: string;
  sector_name: string;
  signal_time: string;
  signal_price: number;
  quality_score: number;
  quality_label: string;
  research_score: number;
  rating: string;
  components: ResearchScore["components"];
  news_count: number;
  notice_count: number;
  average_return: number;
  max_drawdown: number;
  sort_reason: string;
};

type MainWaveStrategyParams = {
  breakout_lookback: number;
  volume_multiplier: number;
  exit_mode: string;
  stop_loss_pct: number;
};

type ResearchScore = {
  symbol: string;
  name: string;
  period: string;
  sector_code: string;
  sector_name: string;
  strategy: string;
  research_only: boolean;
  research_enabled?: boolean;
  research_fetch_enabled?: boolean;
  final_score: number;
  rating: string;
  components: {
    tech: number;
    sector: number;
    news: number;
    notice: number;
    value: number;
    risk: number;
  };
  data_status: Record<string, string>;
  explain: string[];
  research_events: ResearchEvent[];
};

type ResearchEvent = {
  symbol: string;
  type: string;
  source: string;
  title: string;
  summary: string;
  published_at: string;
  sentiment: number;
  impact: number;
};

type ResearchEventDelta = ResearchEvent & {
  impact_share: number;
  component_score_delta: number;
  final_score_delta: number;
};

type ResearchEventScoreGroup = {
  count: number;
  component_weight: number;
  weighted_sentiment: number | null;
  component_score: number;
  final_score_contribution: number;
  event_deltas: ResearchEventDelta[];
};

type ResearchEventScoreTrace = {
  symbol: string;
  source: string;
  research_only: boolean;
  model: string;
  news: ResearchEventScoreGroup;
  notice: ResearchEventScoreGroup;
};

type ResearchRefreshResult = {
  status: string;
  source?: string;
  external_fetch_attempted?: boolean;
  external_fetch_ok?: boolean;
  external_fetch_error?: string;
  fetched?: number;
  merged?: {
    before: number;
    after: number;
    added: number;
    path: string;
  } | null;
  news_count?: number;
  notice_count?: number;
  providers?: {
    provider: string;
    ok: boolean;
    fetched: number;
    error: string;
  }[];
  message?: string;
};

type QmtStatus = {
  market_data: {
    enabled: boolean;
    configured: boolean;
    connected: boolean;
    status: string;
  };
  environment: Record<string, string>;
};

type QmtChecklistItem = {
  key: string;
  label: string;
  ready: boolean;
  detail: string;
};

type BuyChecklist = {
  signalTime: string;
  signalPrice: number;
  latestPrice: number;
  deviation: number;
  chaseRisk: boolean;
  suggestedAmount: number;
  suggestedQuantity: number;
  holdingQuantity: number;
  holdingValue: number;
} | null;

type ExecutionRailTabsProps = {
  activeSymbol: string;
  activePeriod: string;
  activeStrategy: string;
  strategyParams: MainWaveStrategyParams;
  showTradeDetails: boolean;
  referencePrice: number;
  orderQuantity: number | string;
  bidAskRows: readonly (readonly [string, number, number])[];
  strategySignals: StrategySignal[];
  signalPerformance: SignalPerformance;
  researchScore: ResearchScore;
  researchEventScoreTrace: ResearchEventScoreTrace;
  mainWaveOptimization: MainWaveOptimizationRow[];
  mainWaveScan: MainWaveScanRow[];
  shortSwingScan: ShortSwingScanRow[];
  mainWaveScanEnabled: boolean;
  multiPeriodSignals: PeriodSignalSummary[];
  risk: RiskStatus;
  qmt: QmtStatus;
  qmtChecklist: QmtChecklistItem[];
  buyChecklist: BuyChecklist;
};

const tabs = ["盘口", "下单", "风控", "QMT"] as const;
const tabQuery: Record<(typeof tabs)[number], string> = { 盘口: "book", 下单: "ticket", 风控: "risk", QMT: "qmt" };

export function ExecutionRailTabs(props: ExecutionRailTabsProps) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeTab = tabFromQuery(searchParams.get("rail"));

  function selectTab(tab: (typeof tabs)[number]) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", props.activeSymbol);
    params.set("rail", tabQuery[tab]);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  function selectPeriod(period: string) {
    const params = new URLSearchParams(searchParams.toString());
    params.set("symbol", props.activeSymbol);
    params.set("period", period);
    router.replace(`/trading?${params.toString()}`, { scroll: false });
  }

  return (
    <aside className="terminalPanel executionRail">
      <div className="panelTitle"><h2>交易执行</h2><span>SIM ONLY</span></div>
      <div className="railTabs">
        {tabs.map((tab) => (
          <button key={tab} type="button" className={tab === activeTab ? "active" : ""} onClick={() => selectTab(tab)}>{tab}</button>
        ))}
      </div>
      <SignalLevelStrip rows={props.multiPeriodSignals} activePeriod={props.activePeriod} onSelectPeriod={selectPeriod} />
      {activeTab === "盘口" && <OrderBook rows={props.bidAskRows} />}
      {activeTab === "下单" && <OrderTicket {...props} />}
      {activeTab === "风控" && <RiskPanel risk={props.risk} />}
      {activeTab === "QMT" && <QmtPanel qmt={props.qmt} qmtChecklist={props.qmtChecklist} />}
    </aside>
  );
}

function SignalLevelStrip({ rows, activePeriod, onSelectPeriod }: { rows: PeriodSignalSummary[]; activePeriod: string; onSelectPeriod: (period: string) => void }) {
  const buyTotal = rows.reduce((sum, row) => sum + signalSideCount(row.signals, "buy"), 0);
  const sellTotal = rows.reduce((sum, row) => sum + signalSideCount(row.signals, "sell"), 0);

  return (
    <div className="signalLevelStrip">
      <div className="panelTitle subTitle"><h3>多级别绩效</h3><span>买{buyTotal} 卖{sellTotal}</span></div>
      <div className="signalLevelGrid">
        {rows.map((row) => {
          const latest = row.signals.at(-1);
          const buyCount = signalSideCount(row.signals, "buy");
          const sellCount = signalSideCount(row.signals, "sell");
          const perf = row.performance;
          return (
            <button
              key={row.period}
              type="button"
              className={`${row.period === activePeriod ? "active" : ""} ${row.signals.length > 0 ? "hasSignal" : ""}`}
              onClick={() => onSelectPeriod(row.period)}
              title={latest ? `${latest.time} ${sideLabel(latest.side)} ${money(latest.price)}` : "当前级别无信号"}
            >
              <strong>{row.label}</strong>
              <span>{buyCount}/{sellCount}</span>
              <em className={perf.win_rate >= 0.5 ? "upText" : "downText"}>{plainPercent(perf.win_rate)}</em>
              <small className={perf.average_return >= 0 ? "upText" : "downText"}>{plainPercent(perf.average_return)}</small>
              <b>{perf.closed_trades}/{perf.profit_factor.toFixed(1)}</b>
            </button>
          );
        })}
      </div>
      <div className="signalLevelLegend">
        <span>周期</span><span>买/卖</span><span>胜率</span><span>均收</span><span>闭合/盈亏比</span>
      </div>
    </div>
  );
}

function OrderBook({ rows }: { rows: readonly (readonly [string, number, number])[] }) {
  const bidVolume = rows.filter(([level]) => level.startsWith("买")).reduce((total, [, , quantity]) => total + quantity, 0);
  const askVolume = rows.filter(([level]) => level.startsWith("卖")).reduce((total, [, , quantity]) => total + quantity, 0);
  const totalVolume = bidVolume + askVolume;
  const imbalance = totalVolume > 0 ? (bidVolume - askVolume) / totalVolume : 0;
  const tapeRows = rows.slice(2, 8).map(([level, price, quantity], index) => ({
    time: `09:${String(31 + index).padStart(2, "0")}:${String((index * 7) % 60).padStart(2, "0")}`,
    side: level.startsWith("买") ? "B" : "S",
    price,
    quantity: Math.max(100, Math.round(quantity / 2)),
  }));

  return (
    <>
      <div className="panelTitle subTitle"><h3>盘口 / 逐笔</h3><span>SIM QUOTE</span></div>
      <div className="orderBookNote">
        <strong>行情五档未接入</strong>
        <span>当前按最新价 +/- 0.01 生成估算档位，只用于界面占位和风控演示。</span>
      </div>
      <div className="quoteMicroStats">
        <span>委比 <strong className={imbalance >= 0 ? "upText" : "downText"}>{signedPercent(imbalance)}</strong></span>
        <span>委差 <strong>{bidVolume - askVolume}</strong></span>
        <span>外盘 <strong className="upText">{bidVolume}</strong></span>
        <span>内盘 <strong className="downText">{askVolume}</strong></span>
      </div>
      <div className="orderBook">
        {rows.map(([level, price, quantity]) => (
          <div key={level} className={level.startsWith("买") ? "bidRow" : "askRow"}>
            <span>{level}</span>
            <strong>{money(price)}</strong>
            <em>{quantity}</em>
            <i style={{ width: `${Math.max(8, (quantity / Math.max(...rows.map((row) => row[2]))) * 100)}%` }} />
          </div>
        ))}
      </div>
      <div className="tapePanel">
        <div className="panelTitle subTitle"><h3>模拟逐笔</h3><span>ESTIMATED</span></div>
        {tapeRows.map((row) => (
          <div key={`${row.time}-${row.price}`} className={row.side === "B" ? "bidRow" : "askRow"}>
            <span>{row.time}</span>
            <strong>{money(row.price)}</strong>
            <em>{row.quantity}</em>
            <b>{row.side}</b>
          </div>
        ))}
      </div>
    </>
  );
}

function OrderTicket(props: ExecutionRailTabsProps) {
  const quantity = typeof props.orderQuantity === "number" ? props.orderQuantity : 100;
  const latestSignal = props.strategySignals.at(-1);
  const blockExecutionForChaseRisk = shouldBlockPaperExecutionForChaseRisk(props.buyChecklist, latestSignal);
  const priceRows = [
    ["涨停", props.referencePrice * 1.1],
    ["卖一", props.referencePrice + 0.01],
    ["最新", props.referencePrice],
    ["买一", props.referencePrice - 0.01],
    ["跌停", props.referencePrice * 0.9],
  ] as const;
  const quantityRows = [100, 200, 500, 1000];

  return (
    <>
      <BuyChecklistPanel checklist={props.buyChecklist} pinned />
      <div className="ticketTabs">
        <span className={`${latestSignal?.side !== "sell" ? "active " : ""}buyTab`}>买入</span>
        <span className={`${latestSignal?.side === "sell" ? "active " : ""}sellTab`}>卖出</span>
        <span>撤单</span>
      </div>
      <div className="operatorTicket">
        <div className="ticketRow"><span>代码</span><strong>{props.activeSymbol}</strong></div>
        <div className="ticketRow"><span>通道</span><strong>Paper Broker</strong></div>
        <div className="ticketRow"><span>价格</span><strong>{money(props.referencePrice)}</strong></div>
        <div className="ticketRow"><span>数量</span><strong>{props.orderQuantity}</strong></div>
      </div>
      <div className="quickGrid priceGrid">
        {priceRows.map(([label, price]) => (
          <span key={label}><em>{label}</em><strong>{money(price)}</strong></span>
        ))}
      </div>
      <div className="quickGrid qtyGrid">
        {quantityRows.map((row) => <span key={row}>{row}</span>)}
        <span>{Math.min(props.risk.max_order_quantity, quantity * 2)}</span>
        <span>全仓禁用</span>
      </div>
      <div className="ticketRiskLine">
        <span>最大单笔 {props.risk.max_order_quantity}</span>
        <span>单票上限 {(props.risk.max_single_position_ratio * 100).toFixed(0)}%</span>
        <span>{props.risk.manual_stop ? "手动停止 ON" : "风控待检"}</span>
      </div>
      <p>手工下单未开放；当前按钮只执行“最新策略信号”，并经过风控后进入 Paper Broker。</p>
      {blockExecutionForChaseRisk ? (
        <div className="executionBlockedNotice">
          <strong>追高风险，暂停执行</strong>
          <span>最新价较买点偏离 {signedPercent(props.buyChecklist!.deviation)}，回到观察或等待新买点。</span>
        </div>
      ) : (
        <ExecuteSignalButton symbol={props.activeSymbol} period={props.activePeriod} strategy={props.activeStrategy} strategyParams={props.strategyParams} />
      )}
      <SignalPerformancePanel performance={props.signalPerformance} />
      <ResearchScorePanel score={props.researchScore} trace={props.researchEventScoreTrace} />
      {isMainWaveStrategy(props.activeStrategy) && props.mainWaveOptimization.length > 0 && (
        <MainWaveOptimizationPanel rows={props.mainWaveOptimization} activeSymbol={props.activeSymbol} activePeriod={props.activePeriod} />
      )}
      {isMainWaveStrategy(props.activeStrategy) && props.mainWaveScan.length > 0 && <MainWaveScanPanel rows={props.mainWaveScan} activePeriod={props.activePeriod} enabled={props.mainWaveScanEnabled} />}
      {props.activeStrategy === "short_swing_1_2d" && <ShortSwingScanPanel rows={props.shortSwingScan} enabled={props.mainWaveScanEnabled} />}
      {isMainWaveStrategy(props.activeStrategy) && props.showTradeDetails && (
        <MainWaveTradeDetails equityCurve={props.signalPerformance.equity_curve} trades={props.signalPerformance.trades} />
      )}
      <div className="panelTitle subTitle"><h3>策略信号</h3><span>{props.strategySignals.length} SIGNALS</span></div>
      <div className="signalList">
        {props.strategySignals.slice(-4).reverse().map((signal) => (
          <div key={`${signal.time}-${signal.side}`}>
            <strong>{signal.time} {signal.side === "buy" ? "买入" : "卖出"} {money(signal.price)}</strong>
            <span className={`signalBadge ${signal.quality_label ? qualityClass(signal.quality_label) : signalStatusClass(signal.execution_status)}`}>
              {signal.quality_label ? `${signal.quality_label} ${signal.quality_score?.toFixed(0) ?? ""}` : signalStatusLabel(signal.execution_status)}
            </span>
          </div>
        ))}
        {props.strategySignals.length === 0 && <span className="signalEmpty">暂无标准信号</span>}
      </div>
    </>
  );
}

function BuyChecklistPanel({ checklist, pinned = false }: { checklist: BuyChecklist; pinned?: boolean }) {
  return (
    <div className={pinned ? "buyChecklistPanel pinned" : "buyChecklistPanel"}>
      <div className="panelTitle subTitle"><h3>买点检查</h3><span>{checklist ? (checklist.chaseRisk ? "CHASE" : "READY") : "NO BUY"}</span></div>
      {checklist ? (
        <div className="buyChecklistGrid">
          <span><em>买点</em><strong>{checklist.signalTime}</strong></span>
          <span><em>触发价</em><strong>{money(checklist.signalPrice)}</strong></span>
          <span><em>最新价</em><strong>{money(checklist.latestPrice)}</strong></span>
          <span><em>偏离</em><strong className={checklist.chaseRisk ? "downText" : "upText"}>{signedPercent(checklist.deviation)}</strong></span>
          <span><em>追高</em><strong className={checklist.chaseRisk ? "downText" : "upText"}>{checklist.chaseRisk ? "风险" : "否"}</strong></span>
          <span><em>建议金额</em><strong>{money(checklist.suggestedAmount)}</strong></span>
          <span><em>建议股数</em><strong>{checklist.suggestedQuantity}</strong></span>
          <span><em>持仓</em><strong>{checklist.holdingQuantity} / {money(checklist.holdingValue)}</strong></span>
        </div>
      ) : (
        <span className="signalEmpty">当前策略暂无买点检查项</span>
      )}
    </div>
  );
}

function MainWaveOptimizationPanel({ rows, activeSymbol, activePeriod }: { rows: MainWaveOptimizationRow[]; activeSymbol: string; activePeriod: string }) {
  const candidateRows = rows.filter((row) => row.candidate).slice(0, 5);
  const watchRows = rows.filter((row) => row.eligible && !row.candidate).slice(0, 3);
  const recommended = candidateRows[0];
  return (
    <div className="mainWaveOptimization">
      <div className="panelTitle subTitle"><h3>主升浪参数</h3><span>候选 {candidateRows.length}</span></div>
      <div className="mainWaveOptimizationGrid header">
        <span>突破</span><span>量倍</span><span>卖法</span><span>止损</span><span>笔</span><span>均收</span>
      </div>
      {candidateRows.map((row) => <OptimizationRow key={optimizationKey(row)} row={row} activeSymbol={activeSymbol} activePeriod={activePeriod} tone="candidate" />)}
      {watchRows.length > 0 && <div className="optimizationGroupLabel">观察：达标但收益/回撤未过线</div>}
      {watchRows.map((row) => <OptimizationRow key={optimizationKey(row)} row={row} activeSymbol={activeSymbol} activePeriod={activePeriod} tone="watch" />)}
      {recommended && <a className="applyStrategyParams" href={mainWaveApplyHref(activeSymbol, activePeriod, recommended)}>应用推荐参数</a>}
      {candidateRows.length === 0 && <span className="signalEmpty">暂无收益为正且回撤≤20%的候选参数</span>}
    </div>
  );
}

function OptimizationRow({ row, activeSymbol, activePeriod, tone }: { row: MainWaveOptimizationRow; activeSymbol: string; activePeriod: string; tone: "candidate" | "watch" }) {
  return (
    <a className={`mainWaveOptimizationGrid ${tone}`} href={mainWaveDetailHref(activeSymbol, activePeriod, row)}>
      <span>{row.breakout_lookback}</span>
      <span>{row.volume_multiplier.toFixed(1)}</span>
      <span>{exitModeLabel(row.exit_mode)}</span>
      <span>{plainPercent(row.stop_loss_pct)}</span>
      <span>{row.closed_trades}</span>
      <strong className={row.average_return >= 0 ? "upText" : "downText"}>{plainPercent(row.average_return)}</strong>
    </a>
  );
}

function optimizationKey(row: MainWaveOptimizationRow): string {
  return `${row.breakout_lookback}-${row.volume_multiplier}-${row.exit_mode}-${row.stop_loss_pct}`;
}

function MainWaveScanPanel({ rows, activePeriod, enabled }: { rows: MainWaveScanRow[]; activePeriod: string; enabled: boolean }) {
  return (
    <div className="mainWaveScan">
      <div className="panelTitle subTitle"><h3>主升浪研究选股</h3><span>{rows.length} HIT</span></div>
      {!enabled && <a className="scanCandidateRow scanEnableRow" href={`?period=${activePeriod}&strategy=main_wave_trend_v2&scan=1`}>点击研究选股</a>}
      {rows.slice(0, 5).map((row) => (
        <a key={`${row.symbol}-${row.breakout_lookback}-${row.volume_multiplier}-${row.exit_mode}-${row.stop_loss_pct}`} className="scanCandidateRow" href={mainWaveScanHref(row, activePeriod)}>
          <strong>{row.symbol}</strong>
          <span>{row.name}</span>
          <b title={row.sector_name}>{row.rating ?? row.sector_code}</b>
          <em>{(row.research_score ?? row.score).toFixed(1)}</em>
          <small title={row.sort_reason}>技{row.components?.tech?.toFixed(0) ?? "--"} / 闻{row.news_count ?? 0} / 告{row.notice_count ?? 0}</small>
        </a>
      ))}
      {rows.length === 0 && <span className="signalEmpty">暂无主升浪研究候选</span>}
    </div>
  );
}

function ShortSwingScanPanel({ rows, enabled }: { rows: ShortSwingScanRow[]; enabled: boolean }) {
  return (
    <div className="mainWaveScan">
      <div className="panelTitle subTitle"><h3>短线每日选股</h3><span>{rows.length} HIT</span></div>
      {!enabled && <a className="scanCandidateRow scanEnableRow" href="?period=day&strategy=short_swing_1_2d&scan=1">点击短线选股</a>}
      {rows.slice(0, 5).map((row) => (
        <a key={`${row.symbol}-${row.signal_time}`} className="scanCandidateRow" href={shortSwingScanHref(row)}>
          <strong>{row.symbol}</strong>
          <span>{row.name}</span>
          <b title={row.sector_name}>{row.quality_label}</b>
          <em>{row.quality_score.toFixed(1)}</em>
          <small title={row.sort_reason}>研{row.research_score.toFixed(0)} / 闻{row.news_count} / 告{row.notice_count}</small>
        </a>
      ))}
      {rows.length === 0 && <span className="signalEmpty">暂无当日短线候选</span>}
    </div>
  );
}

function shortSwingScanHref(row: ShortSwingScanRow): string {
  const params = new URLSearchParams({
    symbol: row.symbol,
    period: "day",
    strategy: "short_swing_1_2d",
    rail: "ticket",
  });
  return `/trading?${params.toString()}`;
}

function mainWaveScanHref(row: MainWaveScanRow, period: string): string {
  const params = new URLSearchParams({
    symbol: row.symbol,
    period,
    strategy: "main_wave_trend_v2",
    breakout_lookback: String(row.breakout_lookback),
    volume_multiplier: String(row.volume_multiplier),
    exit_mode: row.exit_mode,
    stop_loss_pct: String(row.stop_loss_pct),
    rail: "ticket",
  });
  return `/trading?${params.toString()}`;
}

function MainWaveTradeDetails({ equityCurve, trades }: { equityCurve: EquityPoint[]; trades: SignalTrade[] }) {
  return (
    <div className="mainWaveTradeDetails">
      <div className="panelTitle subTitle"><h3>参数交易明细</h3><span>{trades.length} TRADES</span></div>
      <EquityCurve points={equityCurve} />
      {trades.slice(-8).reverse().map((trade) => (
        <div key={`${trade.entry_time}-${trade.exit_time}`} className="tradeDetailRow">
          <strong className={trade.return_rate >= 0 ? "upText" : "downText"}>{plainPercent(trade.return_rate)}</strong>
          <span>{trade.entry_time} → {trade.exit_time}</span>
          <em>{money(trade.entry_price)} / {money(trade.exit_price)}</em>
          <small>{trade.exit_reason || trade.entry_reason || "--"}</small>
        </div>
      ))}
      {trades.length === 0 && <span className="signalEmpty">暂无闭合交易</span>}
    </div>
  );
}

function EquityCurve({ points }: { points: EquityPoint[] }) {
  if (points.length === 0) return <span className="signalEmpty">暂无收益曲线</span>;
  const width = 260;
  const height = 74;
  const minEquity = Math.min(...points.map((point) => point.equity), 1);
  const maxEquity = Math.max(...points.map((point) => point.equity), 1);
  const span = Math.max(0.0001, maxEquity - minEquity);
  const path = points.map((point, index) => {
    const x = points.length === 1 ? 0 : (index / (points.length - 1)) * width;
    const y = height - ((point.equity - minEquity) / span) * height;
    return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
  const maxDrawdownPoint = points.reduce((current, point, index) => (
    point.drawdown > current.point.drawdown ? { point, index } : current
  ), { point: points[0], index: 0 });
  const markerX = points.length === 1 ? 0 : (maxDrawdownPoint.index / (points.length - 1)) * width;
  const markerY = height - ((maxDrawdownPoint.point.equity - minEquity) / span) * height;
  return (
    <div className="equityCurveBox">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="参数收益曲线">
        <path d={path} />
        <circle cx={markerX} cy={markerY} r="3.5" />
      </svg>
      <div>
        <span>收益 <strong className={points.at(-1)!.equity >= 1 ? "upText" : "downText"}>{plainPercent(points.at(-1)!.equity - 1)}</strong></span>
        <span>最大回撤 <strong className="downText">{plainPercent(maxDrawdownPoint.point.drawdown)}</strong></span>
        <span>回撤点 <strong>{maxDrawdownPoint.point.time}</strong></span>
      </div>
    </div>
  );
}

function mainWaveDetailHref(symbol: string, period: string, row: MainWaveOptimizationRow): string {
  const params = new URLSearchParams({
    symbol,
    period,
    strategy: "main_wave_trend_v2",
    breakout_lookback: String(row.breakout_lookback),
    volume_multiplier: String(row.volume_multiplier),
    exit_mode: row.exit_mode,
    stop_loss_pct: String(row.stop_loss_pct),
    detail: "trades",
    rail: "ticket",
  });
  return `/trading?${params.toString()}`;
}

function mainWaveApplyHref(symbol: string, period: string, row: MainWaveOptimizationRow): string {
  const params = new URLSearchParams({
    symbol,
    period,
    strategy: "main_wave_trend_v2",
    breakout_lookback: String(row.breakout_lookback),
    volume_multiplier: String(row.volume_multiplier),
    exit_mode: row.exit_mode,
    stop_loss_pct: String(row.stop_loss_pct),
    rail: "ticket",
  });
  return `/trading?${params.toString()}`;
}

function exitModeLabel(value: string): string {
  if (value === "ma13_macd") return "13M";
  if (value === "ma7_cross") return "7叉";
  if (value === "ma77") return "77";
  return "全";
}

function SignalPerformancePanel({ performance }: { performance: SignalPerformance }) {
  return (
    <div className="quoteMicroStats signalPerformanceStats">
      <span>闭合 <strong>{performance.closed_trades}</strong></span>
      <span>胜率 <strong className={performance.win_rate >= 0.5 ? "upText" : "downText"}>{plainPercent(performance.win_rate)}</strong></span>
      <span>均收 <strong className={performance.average_return >= 0 ? "upText" : "downText"}>{plainPercent(performance.average_return)}</strong></span>
      <span>盈亏比 <strong>{performance.profit_factor.toFixed(2)}</strong></span>
      <span>回撤 <strong className="downText">{plainPercent(performance.max_drawdown)}</strong></span>
      <span>持有 <strong>{holdingDays(performance.average_holding_days)}</strong></span>
      <span>未平 <strong>{performance.open_trades}</strong></span>
    </div>
  );
}

function holdingDays(value: number | undefined): string {
  if (!value || value <= 0) return "--";
  return `${value.toFixed(1)}天`;
}

function isMainWaveStrategy(value: string): boolean {
  return value === "main_wave_trend_v2" || value === "main_wave_trend_v3";
}

function ResearchScorePanel({ score, trace }: { score: ResearchScore; trace: ResearchEventScoreTrace }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [refreshResult, setRefreshResult] = useState<ResearchRefreshResult | null>(null);
  const rows = [
    ["技术", score.components.tech],
    ["板块", score.components.sector],
    ["新闻", score.components.news],
    ["公告", score.components.notice],
    ["价值", score.components.value],
    ["风险", score.components.risk],
  ] as const;

  async function refreshResearch() {
    setPending(true);
    setRefreshResult(null);
    try {
      const response = await fetch("/api/research/refresh", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ symbol: score.symbol }),
      });
      const payload = await response.json();
      setRefreshResult(payload);
      if (response.ok) router.refresh();
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="researchScorePanel">
      <div className="panelTitle subTitle"><h3>AI研究评分</h3><span>{score.research_enabled === false ? "OFF" : "ON / CACHE"}</span></div>
      <div className="researchScoreHead">
        <strong>{score.final_score.toFixed(1)}</strong>
        <span>{score.rating}</span>
        <em>{score.sector_code || "--"} {score.sector_name || "未归属"}</em>
      </div>
      <div className="researchScoreGrid">
        {rows.map(([label, value]) => (
          <span key={label}>
            <em>{label}</em>
            <strong className={value >= 60 ? "upText" : value < 45 ? "downText" : ""}>{value.toFixed(0)}</strong>
          </span>
        ))}
      </div>
      <div className="researchScoreExplain">
        {score.explain.slice(0, 3).map((row) => <span key={row}>{row}</span>)}
      </div>
      <ResearchEventTraceView trace={trace} />
      <button type="button" className="researchRefreshButton" disabled={pending || score.research_enabled === false} onClick={refreshResearch}>
        {pending ? "刷新中..." : "刷新新闻/公告缓存"}
      </button>
      {refreshResult && <ResearchRefreshResultView result={refreshResult} />}
      <div className="researchEventList">
        {score.research_events.slice(0, 3).map((event) => (
          <span key={`${event.type}-${event.published_at}-${event.title}`}>
            <b>{event.type === "notice" ? "公告" : "新闻"}</b>
            <strong>{event.title}</strong>
            <em>{event.published_at}</em>
          </span>
        ))}
        {score.research_events.length === 0 && <small>暂无本地新闻/公告摘要</small>}
      </div>
    </div>
  );
}

function ResearchEventTraceView({ trace }: { trace: ResearchEventScoreTrace }) {
  const [selected, setSelected] = useState<ResearchEventDelta | null>(null);
  const rows = [
    ["新闻", trace.news],
    ["公告", trace.notice],
  ] as const;
  const topEvents = [...trace.news.event_deltas, ...trace.notice.event_deltas]
    .sort((left, right) => Math.abs(right.final_score_delta) - Math.abs(left.final_score_delta))
    .slice(0, 4);
  return (
    <div className="researchTracePanel">
      <div className="researchTraceSummary">
        {rows.map(([label, group]) => (
          <span key={label}>
            <em>{label}</em>
            <strong className={group.component_score >= 60 ? "upText" : group.component_score < 45 ? "downText" : ""}>
              {group.component_score.toFixed(1)}
            </strong>
            <small>贡献 {signedNumber(group.final_score_contribution)}</small>
          </span>
        ))}
      </div>
      <div className="researchTraceRows">
        {topEvents.map((event) => (
          <button
            key={`${event.type}-${event.published_at}-${event.title}`}
            type="button"
            className={selected?.title === event.title && selected?.published_at === event.published_at ? "active" : ""}
            onClick={() => setSelected(event)}
          >
            <b className={event.final_score_delta >= 0 ? "upText" : "downText"}>{signedNumber(event.final_score_delta)}</b>
            <strong>{event.title}</strong>
            <em>{event.type === "notice" ? "公告" : "新闻"} / 权重{Math.round(event.impact_share * 100)}%</em>
          </button>
        ))}
        {topEvents.length === 0 && <small>暂无评分回溯</small>}
      </div>
      {selected && <ResearchEventDetail event={selected} />}
    </div>
  );
}

function ResearchEventDetail({ event }: { event: ResearchEventDelta }) {
  const direction = event.final_score_delta > 0 ? "拉高评分" : event.final_score_delta < 0 ? "拉低评分" : "不改变评分";
  return (
    <div className="researchTraceDetail">
      <div>
        <strong>{event.title}</strong>
        <button type="button" disabled>详情</button>
      </div>
      <p>{event.summary || "暂无摘要"}</p>
      <div className="researchTraceMeta">
        <span>{event.type === "notice" ? "公告" : "新闻"}</span>
        <span>{researchProviderLabel(event.source)}</span>
        <span>{event.published_at}</span>
        <span>情绪 {event.sentiment.toFixed(2)}</span>
        <span>影响 {event.impact.toFixed(2)}</span>
        <span className={event.final_score_delta >= 0 ? "upText" : "downText"}>{direction} {signedNumber(event.final_score_delta)}</span>
      </div>
      <small>解释：情绪分按影响权重折算到新闻/公告组件，再按组件权重折算到最终研究分。</small>
    </div>
  );
}

function ResearchRefreshResultView({ result }: { result: ResearchRefreshResult }) {
  const ok = result.external_fetch_ok || result.status === "cache_ready";
  const added = result.merged?.added ?? 0;
  const cacheTotal = result.merged?.after ?? (result.news_count ?? 0) + (result.notice_count ?? 0);
  return (
    <div className={`researchRefreshResult ${ok ? "ok" : "warn"}`}>
      <strong>{result.external_fetch_ok ? "巨潮成功" : result.external_fetch_attempted ? "巨潮降级" : "仅读缓存"}</strong>
      <span>拉取 {result.fetched ?? 0}</span>
      <span>新增 {added}</span>
      <span>缓存 {cacheTotal}</span>
      <em>{result.message ?? "--"}</em>
      {result.providers?.map((row) => (
        <small key={row.provider} className={row.ok ? "okText" : "warnText"}>
          {researchProviderLabel(row.provider)} {row.ok ? "OK" : "FAIL"} / {row.fetched}
          {row.error ? ` / ${row.error}` : ""}
        </small>
      ))}
      {result.external_fetch_error ? <small>{result.external_fetch_error}</small> : null}
    </div>
  );
}

function researchProviderLabel(value: string): string {
  if (value === "cninfo") return "巨潮";
  if (value === "eastmoney") return "东方财富";
  return value;
}

function signalSideCount(signals: StrategySignal[], side: StrategySignal["side"]) {
  return signals.filter((signal) => signal.side === side).length;
}

function sideLabel(side: StrategySignal["side"]) {
  return side === "buy" ? "买入" : "卖出";
}

function RiskPanel({ risk }: { risk: RiskStatus }) {
  return (
    <>
      <div className="panelTitle subTitle"><h3>风控台</h3><span>{risk.live_trading_enabled ? "LIVE ENABLED" : "LIVE BLOCKED"}</span></div>
      <div className="riskMeter"><span style={{ width: `${Math.min(100, risk.max_total_position_ratio * 100)}%` }} /></div>
      <div className="riskItems">
        <span>最大单笔 {risk.max_order_quantity}</span>
        <span>单票 {(risk.max_single_position_ratio * 100).toFixed(0)}%</span>
        <span>总仓 {(risk.max_total_position_ratio * 100).toFixed(0)}%</span>
        <span>日亏损 {(risk.daily_loss_limit * 100).toFixed(0)}%</span>
      </div>
      <ManualStopButton enabled={risk.manual_stop} />
    </>
  );
}

function QmtPanel({ qmt, qmtChecklist }: { qmt: QmtStatus; qmtChecklist: QmtChecklistItem[] }) {
  return (
    <>
      <div className="panelTitle subTitle"><h3>QMT 实时行情</h3><span>{qmtMarketStatusLabel(qmt.market_data.status)}</span></div>
      <div className="riskItems">
        <span>启用 {qmt.market_data.enabled ? "ON" : "OFF"}</span>
        <span>配置 {qmt.market_data.configured ? "完整" : "缺失"}</span>
        <span>连接 {qmt.market_data.connected ? "已连接" : "未连接"}</span>
        <span>系统 {qmt.environment.OS ?? "--"}</span>
        <span>xtquant {qmt.environment.XTQUANT ?? "--"}</span>
        <span>客户端 {qmt.environment.QMT_CLIENT_PATH ?? "--"}</span>
      </div>
      <p className="qmtEnvNote">{qmt.environment.OS_NOTE ?? "QMT 状态未读取"}</p>
      <div className="panelTitle subTitle"><h3>QMT 接入清单</h3><span>{qmtChecklist.filter((item) => item.ready).length}/{qmtChecklist.length}</span></div>
      <div className="qmtChecklist">
        {qmtChecklist.map((item) => (
          <div key={item.key} className={item.ready ? "ready" : "blocked"}>
            <strong>{item.label}</strong>
            <span>{item.ready ? "READY" : "WAIT"}</span>
            <small>{item.detail}</small>
          </div>
        ))}
      </div>
    </>
  );
}

function money(value: number): string {
  return value.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function signedPercent(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

function signedNumber(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)}`;
}

function plainPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function signalStatusLabel(value: string | undefined): string {
  if (value === "executed") return "已执行";
  if (value === "risk_rejected") return "风控拒绝";
  return "未执行";
}

function signalStatusClass(value: string | undefined): string {
  if (value === "executed") return "executed";
  if (value === "risk_rejected") return "rejected";
  return "pending";
}

function qualityClass(value: string): string {
  if (value === "强买") return "executed";
  if (value === "观察买") return "pending";
  return "rejected";
}

function qmtMarketStatusLabel(value: string): string {
  if (value === "disabled") return "未启用";
  if (value === "not_connected") return "未连接";
  return value;
}

function tabFromQuery(value: string | null): (typeof tabs)[number] {
  if (value === "ticket") return "下单";
  if (value === "risk") return "风控";
  if (value === "qmt") return "QMT";
  return "盘口";
}
