import { AddStrategyPlanButton } from "../components/AddStrategyPlanButton";

type StrategyMetric = {
  strategy: string;
  signal_count: number;
  closed_trades: number;
  open_trades: number;
  ignored_sells: number;
  win_rate: number;
  average_return: number;
  average_win: number;
  average_loss: number;
  profit_factor: number;
  max_drawdown: number;
  risk_adjusted_score?: number;
  average_holding_signals: number;
  average_holding_days?: number;
};

type CompareResponse = {
  symbol: string;
  name: string;
  period: string;
  limit: number;
  cached: boolean;
  cache_ttl_seconds?: number;
  strategies: StrategyMetric[];
  best: StrategyMetric | null;
};

type PageProps = {
  searchParams?: Promise<{ symbol?: string; period?: string }>;
};

const apiBase = process.env.API_BASE_URL ?? "http://127.0.0.1:18082";
const periods = ["15m", "30m", "60m", "day"];

async function fetchCompare(symbol: string, period: string): Promise<CompareResponse> {
  try {
    const response = await fetch(`${apiBase}/signals/compare?symbol=${symbol}&period=${period}&limit=20000`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) return emptyCompare(symbol, period);
    return (await response.json()) as CompareResponse;
  } catch {
    return emptyCompare(symbol, period);
  }
}

function emptyCompare(symbol: string, period: string): CompareResponse {
  return { symbol, name: "--", period, limit: 20000, cached: false, strategies: [], best: null };
}

function normalizeSymbol(value: string | undefined): string {
  const text = value?.trim().toUpperCase();
  if (!text) return "000001.SZ";
  if (text.includes(".")) return text;
  return /^[69]/.test(text) ? `${text}.SH` : `${text}.SZ`;
}

function normalizePeriod(value: string | undefined): string {
  return value && periods.includes(value) ? value : "day";
}

function pct(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

function tone(value: number): string {
  if (value > 0) return "upText";
  if (value < 0) return "downText";
  return "mutedText";
}

function strategyName(value: string): string {
  if (value === "main_wave_trend") return "旧主升浪";
  if (value === "main_wave_trend_v2") return "主升V2";
  if (value === "main_wave_trend_v3") return "主升V3";
  if (value === "ma_reversion_w_macd") return "反弹";
  return value;
}

export default async function StrategyComparePage({ searchParams }: PageProps) {
  const params = await searchParams;
  const symbol = normalizeSymbol(params?.symbol);
  const period = normalizePeriod(params?.period);
  const compare = await fetchCompare(symbol, period);
  const bestName = compare.best ? strategyName(compare.best.strategy) : "--";

  return (
    <main className="dailyPlanShell">
      <section className="dailyPlanHero">
        <div>
          <p className="eyebrow">STRATEGY COMPARE</p>
          <h1>策略对比</h1>
          <p>只读回测对比，不触发 Paper 或实盘订单。</p>
        </div>
        <div className="dailyPlanStatus">
          <a href={`/trading?symbol=${symbol}&period=${period}&strategy=main_wave_trend_v2`}>回交易面板</a>
          <span>{symbol}</span>
          <span>{period}</span>
          <span>{compare.cached ? "CACHE" : "FRESH"}</span>
        </div>
      </section>

      <section className="strategyCompareSearch">
        <form action="/strategy-compare">
          <input name="symbol" defaultValue={symbol} />
          <select name="period" defaultValue={period}>
            {periods.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
          <button type="submit">对比</button>
        </form>
      </section>

      <section className="dailyPlanCards">
        <article><span>标的</span><strong>{compare.symbol}</strong></article>
        <article><span>名称</span><strong>{compare.name}</strong></article>
        <article className="strategyBestCard">
          <span>最佳策略</span>
          <strong>{bestName}</strong>
          {compare.best && (
            <AddStrategyPlanButton
              symbol={compare.symbol}
              name={compare.name}
              strategy={compare.best.strategy}
              strategyLabel={bestName}
              period={period}
              averageReturn={compare.best.average_return}
              winRate={compare.best.win_rate}
              maxDrawdown={compare.best.max_drawdown}
            />
          )}
        </article>
        <article><span>缓存</span><strong>{compare.cached ? `${compare.cache_ttl_seconds ?? 0}s` : "新算"}</strong></article>
      </section>

      <section className="planPanel wide">
        <div className="planPanelTitle"><h2>策略表现</h2><span>{compare.strategies.length} ROWS</span></div>
        <div className="compareTable">
          <div className="compareTableHead">
            <span>策略</span><span>信号</span><span>闭合</span><span>持有</span><span>胜率</span><span>均收益</span><span>均赢</span><span>均亏</span><span>PF</span><span>回撤</span><span>风险分</span>
          </div>
          {compare.strategies.map((row) => (
            <a key={row.strategy} className={compare.best?.strategy === row.strategy ? "compareTableRow best" : "compareTableRow"} href={`/trading?symbol=${symbol}&period=${period}&strategy=${row.strategy}`}>
              <strong>{strategyName(row.strategy)}</strong>
              <span>{row.signal_count}</span>
              <span>{row.closed_trades}</span>
              <span>{holdingDays(row.average_holding_days)}</span>
              <span>{pct(row.win_rate)}</span>
              <span className={tone(row.average_return)}>{pct(row.average_return)}</span>
              <span className="upText">{pct(row.average_win)}</span>
              <span className="downText">{pct(row.average_loss)}</span>
              <span>{Number(row.profit_factor).toFixed(2)}</span>
              <span className="downText">{pct(row.max_drawdown)}</span>
              <span>{Number(row.risk_adjusted_score ?? 0).toFixed(2)}</span>
            </a>
          ))}
          {compare.strategies.length === 0 && <p className="planEmpty">暂无策略对比数据。</p>}
        </div>
      </section>
    </main>
  );
}

function holdingDays(value: number | undefined): string {
  if (!value || value <= 0) return "--";
  return `${value.toFixed(1)}天`;
}
