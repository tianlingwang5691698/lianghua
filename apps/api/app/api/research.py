from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.data import MARKET_MONITOR_GROUPS, bars as market_bars, symbol_name
from app.core.config import settings
from app.core.database import get_db
from app.services.research_event_store import (
    list_research_events,
    merge_research_events,
    seed_research_events_from_json,
    trace_research_event_scores,
)
from packages.backtest.main_wave_optimizer import optimize_main_wave_trend
from packages.backtest.signal_performance import evaluate_signal_performance
from packages.research import (
    IpoReportInput,
    ResearchInput,
    build_ipo_report,
    fetch_research_sources,
    research_fetch_status,
    score_stock_research,
    send_markdown_to_bot,
    summarize_research_events,
)
from packages.strategies.ma_reversion_w_macd import ma_reversion_w_macd_signals
from packages.strategies.main_wave_trend import main_wave_trend_signals, normalize_main_wave_params
from packages.strategies.short_swing_1_2d import short_swing_1_2d_signals

router = APIRouter(prefix="/research", tags=["research"])


class IpoReportRequest(BaseModel):
    name: str
    code: str
    sector: str
    market: str
    subscription_date: str
    payment_date: str
    issue_price: float
    issue_pe: float
    industry_pe: float
    lot_shares: int
    available_quota: int
    cash_available: float | None = None
    theme_matched: bool = False
    revenue_growth: float | None = None
    profit_growth: float | None = None
    gross_margin: float | None = None
    operating_cashflow_positive: bool | None = None
    has_import_substitution: bool | None = None
    has_high_growth_applications: bool | None = None
    customer_concentration_risk: bool | None = None
    tech_barrier: str | None = None
    market_sentiment_score: float | None = None


@router.post("/ipo/report")
def ipo_report(payload: IpoReportRequest) -> dict[str, object]:
    report = build_ipo_report(_ipo_report_input(payload))
    report["bot_ready"] = bool(settings.report_bot_webhook_url)
    report["bot_provider"] = settings.report_bot_provider
    return report


@router.post("/ipo/send")
def ipo_report_send(payload: IpoReportRequest) -> dict[str, object]:
    report = build_ipo_report(_ipo_report_input(payload))
    send_result = send_markdown_to_bot(
        title=f"新股申购报告 {payload.name} {payload.code}",
        markdown=str(report["markdown"]),
        webhook_url=settings.report_bot_webhook_url,
        provider=settings.report_bot_provider,
        timeout=settings.report_bot_timeout,
    )
    return {
        "research_only": True,
        "report": report,
        "bot": {
            "configured": send_result.configured,
            "ok": send_result.ok,
            "provider": send_result.provider,
            "status": send_result.status,
            "message": send_result.message,
        },
    }


@router.get("/score")
def research_score(
    symbol: str = "000001.SZ",
    period: str = "day",
    limit: int = 20000,
    strategy: str = "main_wave_trend",
    breakout_lookback: int = 20,
    volume_multiplier: float = 1.2,
    exit_mode: str = "any",
    stop_loss_pct: float = 0.0,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if not settings.research_enabled:
        return _disabled_score(symbol=symbol, period=period, strategy=strategy)
    seed_research_events_from_json(db, settings.research_events_path)
    safe_limit = min(max(limit, 1), 20000)
    rows = market_bars(symbol=symbol, limit=safe_limit, period=period)
    signals = _strategy_signals(
        rows,
        strategy=strategy,
        breakout_lookback=breakout_lookback,
        volume_multiplier=volume_multiplier,
        exit_mode=exit_mode,
        stop_loss_pct=stop_loss_pct,
    )
    performance = evaluate_signal_performance(signals)
    sector = _symbol_sector(symbol)
    research_events = summarize_research_events(list_research_events(db, symbol))
    candidate = False
    if strategy == "main_wave_trend":
        optimization = optimize_main_wave_trend(rows, min_closed_trades=10)
        candidate = any(
            bool(row["candidate"])
            and int(row["breakout_lookback"]) == breakout_lookback
            and float(row["volume_multiplier"]) == float(volume_multiplier)
            and str(row["exit_mode"]) == exit_mode
            and float(row["stop_loss_pct"]) == float(stop_loss_pct)
            for row in optimization
        )
    return {
        "period": period,
        "research_enabled": settings.research_enabled,
        "research_fetch_enabled": settings.research_fetch_enabled,
        **score_stock_research(ResearchInput(
            symbol=symbol,
            name=symbol_name(symbol),
            sector_code=sector["code"],
            sector_name=sector["name"],
            is_leader=sector["leader"],
            strategy=strategy,
            closed_trades=int(performance["closed_trades"]),
            win_rate=float(performance["win_rate"]),
            average_return=float(performance["average_return"]),
            profit_factor=float(performance["profit_factor"]),
            max_drawdown=float(performance["max_drawdown"]),
            candidate=candidate,
            news_sentiment=research_events["news_sentiment"],
            notice_sentiment=research_events["notice_sentiment"],
            news_count=int(research_events["news_count"]),
            notice_count=int(research_events["notice_count"]),
            research_source=str(research_events["source"]),
        )),
        "research_events": research_events["latest"],
    }


@router.get("/events")
def research_events(symbol: str = "000001.SZ", db: Session = Depends(get_db)) -> dict[str, object]:
    seed_research_events_from_json(db, settings.research_events_path)
    events = list_research_events(db, symbol)
    summary = summarize_research_events(events)
    return {
        "symbol": symbol,
        "source": summary["source"],
        "news_count": summary["news_count"],
        "notice_count": summary["notice_count"],
        "events": summary["latest"],
    }


@router.get("/event-score-trace")
def research_event_score_trace(symbol: str = "000001.SZ", limit: int = 100, db: Session = Depends(get_db)) -> dict[str, object]:
    seed_research_events_from_json(db, settings.research_events_path)
    safe_limit = min(max(limit, 1), 500)
    trace = trace_research_event_scores(db, symbol, limit=safe_limit)
    trace["research_only"] = True
    trace["model"] = "deterministic_sentiment_impact_v1"
    return trace


@router.get("/status")
def research_status() -> dict[str, object]:
    return research_fetch_status(
        enabled=settings.research_enabled,
        fetch_enabled=settings.research_fetch_enabled,
        timeout=settings.research_fetch_timeout,
        path=settings.research_events_path,
    )


@router.post("/refresh")
def research_refresh(symbol: str = "000001.SZ", db: Session = Depends(get_db)) -> dict[str, object]:
    seed_research_events_from_json(db, settings.research_events_path)
    provider_results: list[dict[str, object]] = []
    fetched_events = []
    if settings.research_enabled and settings.research_fetch_enabled:
        fetched_events, provider_results = fetch_research_sources(symbol, timeout=settings.research_fetch_timeout)
    merge_result = merge_research_events(db, fetched_events) if fetched_events else None
    events = list_research_events(db, symbol)
    summary = summarize_research_events(events)
    fetched = len(fetched_events)
    errors = "; ".join(str(row["error"]) for row in provider_results if row["error"])
    return {
        "symbol": symbol,
        "enabled": settings.research_enabled,
        "fetch_enabled": settings.research_fetch_enabled,
        "status": "cache_ready" if events else "cache_empty",
        "external_fetch_attempted": settings.research_enabled and settings.research_fetch_enabled,
        "external_fetch_ok": any(bool(row["ok"]) for row in provider_results),
        "external_fetch_error": errors,
        "fetched": fetched,
        "merged": merge_result,
        "providers": provider_results,
        "message": _refresh_message(fetched=fetched, provider_results=provider_results, cached=len(events)),
        "source": summary["source"],
        "news_count": summary["news_count"],
        "notice_count": summary["notice_count"],
        "events": summary["latest"],
    }


@router.get("/main-wave/scan")
def main_wave_research_scan(
    period: str = "day",
    limit: int = 20000,
    min_closed_trades: int = 10,
    max_symbols: int = 20,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    seed_research_events_from_json(db, settings.research_events_path)
    safe_limit = min(max(limit, 1), 20000)
    safe_min_trades = min(max(min_closed_trades, 1), 100)
    symbols = _scan_symbols()[: min(max(max_symbols, 1), 80)]
    rows: list[dict[str, object]] = []
    for symbol in symbols:
        bars = market_bars(symbol=symbol, limit=safe_limit, period=period)
        optimization = optimize_main_wave_trend(bars, min_closed_trades=safe_min_trades)
        best = next((row for row in optimization if bool(row["candidate"])), None) or (optimization[0] if optimization else None)
        if best is None:
            continue
        performance = {
            "closed_trades": int(best["closed_trades"]),
            "win_rate": float(best["win_rate"]),
            "average_return": float(best["average_return"]),
            "profit_factor": float(best["profit_factor"]),
            "max_drawdown": float(best["max_drawdown"]),
        }
        sector = _symbol_sector(symbol)
        research_events = summarize_research_events(list_research_events(db, symbol))
        score = score_stock_research(ResearchInput(
            symbol=symbol,
            name=symbol_name(symbol),
            sector_code=str(sector["code"]),
            sector_name=str(sector["name"]),
            is_leader=bool(sector["leader"]),
            strategy="main_wave_trend",
            candidate=bool(best["candidate"]),
            news_sentiment=research_events["news_sentiment"],
            notice_sentiment=research_events["notice_sentiment"],
            news_count=int(research_events["news_count"]),
            notice_count=int(research_events["notice_count"]),
            research_source=str(research_events["source"]),
            **performance,
        ))
        rows.append({
            "symbol": symbol,
            "name": symbol_name(symbol),
            "period": period,
            "sector_id": str(sector["code"]).lower(),
            "sector_code": sector["code"],
            "sector_name": sector["name"],
            "is_leader": sector["leader"],
            "research_score": score["final_score"],
            "rating": score["rating"],
            "components": score["components"],
            "news_count": research_events["news_count"],
            "notice_count": research_events["notice_count"],
            "sort_reason": f"research={score['final_score']};tech={score['components']['tech']};rating={score['rating']}",
            **best,
        })
    rows.sort(key=lambda row: (float(row["research_score"]), bool(row["candidate"]), float(row["score"])), reverse=True)
    return {
        "period": period,
        "strategy": "main_wave_trend",
        "research_only": True,
        "min_closed_trades": safe_min_trades,
        "scanned": len(symbols),
        "candidates": rows,
    }


@router.get("/short-swing/scan")
def short_swing_research_scan(
    limit: int = 20000,
    max_symbols: int = 20,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    seed_research_events_from_json(db, settings.research_events_path)
    safe_limit = min(max(limit, 1), 20000)
    symbols = _scan_symbols()[: min(max(max_symbols, 1), 80)]
    rows: list[dict[str, object]] = []
    for symbol in symbols:
        bars = market_bars(symbol=symbol, limit=safe_limit, period="day")
        if not bars:
            continue
        signals = short_swing_1_2d_signals(bars)
        latest_buy = next((signal for signal in reversed(signals) if signal.side.value == "buy"), None)
        if latest_buy is None or str(latest_buy.time) != str(bars[-1]["trade_date"]):
            continue
        performance = evaluate_signal_performance(_format_short_swing_signals(signals))
        sector = _symbol_sector(symbol)
        research_events = summarize_research_events(list_research_events(db, symbol))
        score = score_stock_research(ResearchInput(
            symbol=symbol,
            name=symbol_name(symbol),
            sector_code=str(sector["code"]),
            sector_name=str(sector["name"]),
            is_leader=bool(sector["leader"]),
            strategy="short_swing_1_2d",
            closed_trades=int(performance["closed_trades"]),
            win_rate=float(performance["win_rate"]),
            average_return=float(performance["average_return"]),
            profit_factor=float(performance["profit_factor"]),
            max_drawdown=float(performance["max_drawdown"]),
            candidate=True,
            news_sentiment=research_events["news_sentiment"],
            notice_sentiment=research_events["notice_sentiment"],
            news_count=int(research_events["news_count"]),
            notice_count=int(research_events["notice_count"]),
            research_source=str(research_events["source"]),
        ))
        rows.append({
            "symbol": symbol,
            "name": symbol_name(symbol),
            "period": "day",
            "sector_code": sector["code"],
            "sector_name": sector["name"],
            "is_leader": sector["leader"],
            "signal_time": latest_buy.time,
            "signal_price": latest_buy.price,
            "quality_score": latest_buy.quality_score,
            "quality_label": latest_buy.quality_label,
            "research_score": score["final_score"],
            "rating": score["rating"],
            "components": score["components"],
            "news_count": research_events["news_count"],
            "notice_count": research_events["notice_count"],
            "closed_trades": performance["closed_trades"],
            "win_rate": performance["win_rate"],
            "average_return": performance["average_return"],
            "max_drawdown": performance["max_drawdown"],
            "sort_reason": f"quality={latest_buy.quality_score};research={score['final_score']};rating={score['rating']}",
        })
    rows.sort(key=lambda row: (float(row["quality_score"] or 0), float(row["research_score"])), reverse=True)
    return {
        "period": "day",
        "strategy": "short_swing_1_2d",
        "research_only": True,
        "scanned": len(symbols),
        "candidates": rows,
    }


def _strategy_signals(
    rows: list[dict[str, object]],
    *,
    strategy: str,
    breakout_lookback: int,
    volume_multiplier: float,
    exit_mode: str,
    stop_loss_pct: float,
) -> list[dict[str, object]]:
    if strategy == "main_wave_trend":
        signals = main_wave_trend_signals(
            rows,
            **normalize_main_wave_params(
                breakout_lookback=breakout_lookback,
                volume_multiplier=volume_multiplier,
                exit_mode=exit_mode,
                stop_loss_pct=stop_loss_pct,
            ),
        )
    elif strategy == "short_swing_1_2d":
        signals = short_swing_1_2d_signals(rows)
    else:
        signals = ma_reversion_w_macd_signals(rows)
    return [{
        "symbol": getattr(signal, "symbol"),
        "time": getattr(signal, "time"),
        "side": getattr(signal, "side").value,
        "price": getattr(signal, "price"),
        "quantity": getattr(signal, "quantity"),
        "reason": getattr(signal, "reason"),
        "strategy": strategy,
    } for signal in signals]


def _format_short_swing_signals(signals: list[object]) -> list[dict[str, object]]:
    return [{
        "symbol": getattr(signal, "symbol"),
        "time": getattr(signal, "time"),
        "side": getattr(signal, "side").value,
        "price": getattr(signal, "price"),
        "quantity": getattr(signal, "quantity"),
        "reason": getattr(signal, "reason"),
        "strategy": "short_swing_1_2d",
    } for signal in signals]


def _scan_symbols() -> list[str]:
    rows: list[str] = []
    for group in MARKET_MONITOR_GROUPS:
        if group["mode"] == "sector":
            rows.extend(str(symbol) for symbol in group["symbols"])
    return list(dict.fromkeys(rows))


def _symbol_sector(symbol: str) -> dict[str, object]:
    for group in MARKET_MONITOR_GROUPS:
        if group["mode"] != "sector":
            continue
        symbols = [str(row) for row in group["symbols"]]
        if symbol in symbols:
            return {
                "code": str(group["code"]),
                "name": str(group["name"]),
                "leader": symbol in group["leaders"],
            }
    return {"code": "", "name": "", "leader": False}


def _refresh_message(*, fetched: int, provider_results: list[dict[str, object]], cached: int) -> str:
    if fetched:
        return f"研究刷新完成，拉取 {fetched} 条，当前缓存 {cached} 条。"
    if any(row["error"] for row in provider_results):
        return f"研究刷新失败，已降级读取数据库缓存；当前缓存 {cached} 条。"
    return f"暂无新新闻/公告，当前数据库缓存 {cached} 条。"


def _ipo_report_input(payload: IpoReportRequest) -> IpoReportInput:
    return IpoReportInput(
        name=payload.name,
        code=payload.code,
        sector=payload.sector,
        market=payload.market,
        subscription_date=payload.subscription_date,
        payment_date=payload.payment_date,
        issue_price=payload.issue_price,
        issue_pe=payload.issue_pe,
        industry_pe=payload.industry_pe,
        lot_shares=payload.lot_shares,
        available_quota=payload.available_quota,
        cash_available=payload.cash_available,
        theme_matched=payload.theme_matched,
        revenue_growth=payload.revenue_growth,
        profit_growth=payload.profit_growth,
        gross_margin=payload.gross_margin,
        operating_cashflow_positive=payload.operating_cashflow_positive,
        has_import_substitution=payload.has_import_substitution,
        has_high_growth_applications=payload.has_high_growth_applications,
        customer_concentration_risk=payload.customer_concentration_risk,
        tech_barrier=payload.tech_barrier,
        market_sentiment_score=payload.market_sentiment_score,
    )


def _disabled_score(symbol: str, period: str, strategy: str) -> dict[str, object]:
    return {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "period": period,
        "sector_code": "",
        "sector_name": "",
        "strategy": strategy,
        "research_only": True,
        "research_enabled": False,
        "research_fetch_enabled": False,
        "final_score": 0,
        "rating": "关闭",
        "components": {"tech": 0, "sector": 0, "news": 0, "notice": 0, "value": 0, "risk": 0},
        "weights": {"tech": 0, "sector": 0, "news": 0, "notice": 0, "value": 0, "risk_penalty": 0},
        "explain": ["研究评分模块已关闭"],
        "data_status": {"news": "disabled", "notice": "disabled", "value": "disabled", "tech": "disabled"},
        "research_events": [],
    }
