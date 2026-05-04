type HistoryDay = {
  plan_date: string;
  total: number;
  confirmed: number;
  rejected: number;
  executed: number;
  reviewed: number;
  hit: number;
  miss: number;
  hit_rate: number;
  avg_return: number;
  items: HistoryItem[];
};

type HistoryItem = {
  symbol: string;
  name: string;
  action: string;
  strategy: string;
  reason: string;
  status: string;
  execution_status: string;
  outcome_status: string;
  outcome_return: number | null;
  outcome_note: string | null;
};

type DailyPlanHistory = {
  days: HistoryDay[];
  strategies: StrategyReview[];
  total_days: number;
  reviewed_days: number;
  avg_hit_rate: number;
  avg_return: number;
};

type StrategyReview = {
  strategy: string;
  total: number;
  confirmed: number;
  executed: number;
  reviewed: number;
  hit: number;
  miss: number;
  hit_rate: number;
  avg_return: number;
};

const apiBase = process.env.API_BASE_URL ?? "http://localhost:8000";

async function fetchHistory(): Promise<DailyPlanHistory> {
  try {
    const response = await fetch(`${apiBase}/daily-plan/history?limit=60`, { cache: "no-store" });
    if (!response.ok) return emptyHistory();
    return (await response.json()) as DailyPlanHistory;
  } catch {
    return emptyHistory();
  }
}

function emptyHistory(): DailyPlanHistory {
  return { days: [], strategies: [], total_days: 0, reviewed_days: 0, avg_hit_rate: 0, avg_return: 0 };
}

function pct(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

function tone(value: number): string {
  if (value > 0) return "upText";
  if (value < 0) return "downText";
  return "mutedText";
}

export default async function DailyPlanHistoryPage() {
  const history = await fetchHistory();
  return (
    <main className="dailyPlanShell">
      <section className="dailyPlanHero">
        <div>
          <p className="eyebrow">DAILY PLAN REVIEW</p>
          <h1>历史计划复盘</h1>
          <p>按日期查看确认、执行、命中率和次日收益，仍然只做研究统计。</p>
        </div>
        <div className="dailyPlanStatus">
          <a href="/daily-plan">返回计划</a>
          <span>{history.total_days} DAYS</span>
          <span>{history.reviewed_days} REVIEWED</span>
        </div>
      </section>

      <section className="dailyPlanCards">
        <article><span>复盘天数</span><strong>{history.reviewed_days}</strong></article>
        <article><span>平均命中率</span><strong>{pct(history.avg_hit_rate)}</strong></article>
        <article><span>平均收益</span><strong className={tone(history.avg_return)}>{pct(history.avg_return)}</strong></article>
        <article><span>计划天数</span><strong>{history.total_days}</strong></article>
      </section>

      <section className="planPanel wide">
        <div className="planPanelTitle"><h2>策略复盘</h2><span>{history.strategies.length} STRATEGIES</span></div>
        <div className="strategyReviewGrid">
          {history.strategies.map((row) => (
            <article key={row.strategy} className="strategyReviewCard">
              <strong>{strategyName(row.strategy)}</strong>
              <div><span>计划</span><b>{row.total}</b></div>
              <div><span>确认</span><b>{row.confirmed}</b></div>
              <div><span>执行</span><b>{row.executed}</b></div>
              <div><span>命中</span><b className="upText">{row.hit}</b></div>
              <div><span>未中</span><b className="downText">{row.miss}</b></div>
              <div><span>命中率</span><b>{pct(row.hit_rate)}</b></div>
              <div><span>均收益</span><b className={tone(row.avg_return)}>{pct(row.avg_return)}</b></div>
            </article>
          ))}
          {history.strategies.length === 0 && <p className="planEmpty">暂无策略复盘。</p>}
        </div>
      </section>

      <section className="planPanel wide">
        <div className="planPanelTitle"><h2>日期复盘</h2><span>{history.days.length} ROWS</span></div>
        <div className="historyTable">
          <div className="historyTableHead">
            <span>日期</span><span>计划</span><span>确认</span><span>执行</span><span>命中</span><span>未中</span><span>命中率</span><span>均收益</span>
          </div>
          {history.days.map((row) => (
            <details key={row.plan_date} className="historyDay">
              <summary className="historyTableRow">
                <strong>{row.plan_date}</strong>
                <span>{row.total}</span>
                <span>{row.confirmed}</span>
                <span>{row.executed}</span>
                <span className="upText">{row.hit}</span>
                <span className="downText">{row.miss}</span>
                <span>{pct(row.hit_rate)}</span>
                <span className={tone(row.avg_return)}>{pct(row.avg_return)}</span>
              </summary>
              <div className="historyItems">
                {row.items.map((item) => (
                  <a key={`${row.plan_date}-${item.symbol}-${item.action}-${item.strategy}`} className="historyItemRow" href={`/trading?symbol=${item.symbol}&period=day&strategy=${item.strategy}`}>
                    <strong>{item.symbol}</strong>
                    <span>{item.name || "--"}</span>
                    <span>{item.action}</span>
                    <span>{item.strategy}</span>
                    <span>{statusLabel(item.status, item.execution_status, item.outcome_status)}</span>
                    <span className={tone(item.outcome_return ?? 0)}>{item.outcome_return === null ? "--" : pct(item.outcome_return)}</span>
                    <em>{item.reason || item.outcome_note || "--"}</em>
                  </a>
                ))}
              </div>
            </details>
          ))}
          {history.days.length === 0 && <p className="planEmpty">暂无历史计划。</p>}
        </div>
      </section>
    </main>
  );
}

function statusLabel(status: string, execution: string, outcome: string): string {
  return `${status}/${execution}/${outcome}`;
}

function strategyName(strategy: string): string {
  if (strategy === "short_swing_1_2d") return "短线 1-2 天";
  if (strategy === "main_wave_trend") return "旧主升(已停用)";
  if (strategy === "main_wave_trend_v2") return "主升V2";
  if (strategy === "main_wave_trend_v3") return "主升V3";
  return strategy;
}
