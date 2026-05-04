from datetime import date
from time import monotonic

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.data import MARKET_MONITOR_GROUPS, bars as market_bars, symbol_name
from app.core.database import get_db
from app.models import OrderRecord
from packages.backtest.main_wave_optimizer import optimize_main_wave_trend
from packages.backtest.signal_performance import evaluate_signal_performance
from packages.core.entities import Bar, Signal, Side
from packages.strategies.ma_reversion_w_macd import ma_reversion_w_macd_signals
from packages.strategies.main_wave_trend_v2 import main_wave_trend_v2_signals
from packages.strategies.main_wave_trend_v3 import main_wave_trend_v3_signals
from packages.strategies.moving_average import MovingAverageCrossStrategy
from packages.strategies.short_quick_v1 import short_quick_v1_signals
from packages.strategies.short_swing_1_2d import short_swing_1_2d_signals

router = APIRouter(prefix="/signals", tags=["signals"])
SIGNAL_PERIODS = {"15m", "30m", "60m", "day"}
COMPARE_CACHE_TTL_SECONDS = 600
_compare_cache: dict[tuple[str, str, int], tuple[float, dict[str, object]]] = {}


@router.get("/standard")
def standard_signals(
    symbol: str = "000001.SZ",
    period: str = "day",
    limit: int = 160,
    strategy: str = "moving_average_cross",
    breakout_lookback: int = 20,
    volume_multiplier: float = 1.2,
    exit_mode: str = "any",
    stop_loss_pct: float = 0.0,
) -> list[dict[str, object]]:
    if period.lower() not in SIGNAL_PERIODS:
        return []
    safe_limit = min(max(limit, 1), 20000)
    rows = market_bars(symbol=symbol, limit=safe_limit, period=period)
    if strategy == "ma_reversion_w_macd":
        return [
            _format_timed_signal(signal, strategy)
            for signal in ma_reversion_w_macd_signals(rows, **_ma_reversion_params(period))
        ]
    if strategy == "main_wave_trend":
        return [
            _format_timed_signal(signal, strategy)
            for signal in main_wave_trend_v2_signals(rows, **_main_wave_period_params(period))
        ]
    if strategy == "main_wave_trend_v2":
        return [
            _format_timed_signal(signal, strategy)
            for signal in main_wave_trend_v2_signals(rows, **_main_wave_period_params(period))
        ]
    if strategy == "main_wave_trend_v3":
        return [
            _format_timed_signal(signal, strategy)
            for signal in main_wave_trend_v3_signals(rows, **_main_wave_period_params(period))
        ]
    if strategy == "short_quick_v1":
        if period.lower() not in {"15m", "30m", "60m"}:
            return []
        return [
            _format_timed_signal(signal, strategy)
            for signal in short_quick_v1_signals(rows, **_short_quick_period_params(period))
        ]
    if strategy == "short_swing_1_2d":
        if period.lower() != "day":
            return []
        return [_format_timed_signal(signal, strategy) for signal in short_swing_1_2d_signals(rows)]

    bars = []
    for row in rows:
        bar = _to_bar(row)
        if bar is not None:
            bars.append(bar)
    if not bars:
        return []

    if strategy == "buy_and_hold":
        first = bars[0]
        return [_format_signal(Signal(first.symbol, Side.BUY, 100, "buy and hold entry"), first, strategy)]

    if strategy != "moving_average_cross":
        return []

    strategy_runner = MovingAverageCrossStrategy()
    history: list[Bar] = []
    output: list[dict[str, object]] = []
    for bar in bars:
        for signal in strategy_runner.on_bar(bar, history):
            output.append(_format_signal(signal, bar, strategy))
        history.append(bar)
    return output


@router.get("/status")
def signal_status(
    symbol: str = "000001.SZ",
    period: str = "day",
    limit: int = 160,
    strategy: str = "moving_average_cross",
    breakout_lookback: int = 20,
    volume_multiplier: float = 1.2,
    exit_mode: str = "any",
    stop_loss_pct: float = 0.0,
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    signals = standard_signals(
        symbol=symbol,
        period=period,
        limit=limit,
        strategy=strategy,
        breakout_lookback=breakout_lookback,
        volume_multiplier=volume_multiplier,
        exit_mode=exit_mode,
        stop_loss_pct=stop_loss_pct,
    )
    orders = db.query(OrderRecord).filter(OrderRecord.symbol == symbol).order_by(OrderRecord.id.desc()).all()
    return [{**signal, **_execution_status(signal, orders)} for signal in signals]


@router.get("/performance")
def signal_performance(
    symbol: str = "000001.SZ",
    period: str = "day",
    limit: int = 20000,
    strategy: str = "ma_reversion_w_macd",
    breakout_lookback: int = 20,
    volume_multiplier: float = 1.2,
    exit_mode: str = "any",
    stop_loss_pct: float = 0.0,
) -> dict[str, object]:
    signals = standard_signals(
        symbol=symbol,
        period=period,
        limit=limit,
        strategy=strategy,
        breakout_lookback=breakout_lookback,
        volume_multiplier=volume_multiplier,
        exit_mode=exit_mode,
        stop_loss_pct=stop_loss_pct,
    )
    return {
        "symbol": symbol,
        "period": period,
        "strategy": strategy,
        "signal_count": len(signals),
        **evaluate_signal_performance(signals),
    }


@router.get("/compare")
def signal_compare(
    symbol: str = "000001.SZ",
    period: str = "day",
    limit: int = 20000,
    refresh: bool = False,
) -> dict[str, object]:
    safe_limit = min(max(limit, 1), 20000)
    cache_key = (symbol.upper(), period.lower(), safe_limit)
    now = monotonic()
    cached = _compare_cache.get(cache_key)
    if cached is not None and not refresh and now - cached[0] < COMPARE_CACHE_TTL_SECONDS:
        return {**cached[1], "cached": True}
    strategies = _compare_strategies(period)
    rows = [
        signal_performance(symbol=symbol, period=period, limit=safe_limit, strategy=strategy)
        for strategy in strategies
    ]
    rows = [{**row, "risk_adjusted_score": _risk_adjusted_score(row, period)} for row in rows]
    ranked = sorted(
        rows,
        key=lambda row: (
            float(row["risk_adjusted_score"]),
            float(row["profit_factor"]),
            -float(row["max_drawdown"]),
        ),
        reverse=True,
    )
    payload = {
        "symbol": symbol,
        "name": symbol_name(symbol),
        "period": period,
        "limit": safe_limit,
        "cached": False,
        "cache_ttl_seconds": COMPARE_CACHE_TTL_SECONDS,
        "strategies": rows,
        "best": ranked[0] if ranked else None,
    }
    _compare_cache[cache_key] = (now, payload)
    return payload


def _risk_adjusted_score(row: dict[str, object], period: str) -> float:
    closed = int(row.get("closed_trades") or 0)
    if closed < 10:
        return -100.0 + closed
    average_return = float(row.get("average_return") or 0)
    profit_factor = float(row.get("profit_factor") or 0)
    win_rate = float(row.get("win_rate") or 0)
    max_drawdown = float(row.get("max_drawdown") or 0)
    holding_days = float(row.get("average_holding_days") or 0)
    holding_limit = _main_wave_holding_limit_days(period)
    overstay_penalty = max(holding_days - holding_limit, 0.0) * 0.45 if _is_main_wave_strategy(str(row.get("strategy"))) else 0.0
    return round(average_return * 100 + profit_factor * 2 + win_rate * 3 - max_drawdown * 12 - overstay_penalty, 4)


def _main_wave_holding_limit_days(period: str) -> float:
    return {
        "15m": 2.0,
        "30m": 3.0,
        "60m": 6.0,
        "day": 10.0,
    }.get(period.lower(), 10.0)


def _compare_strategies(period: str) -> list[str]:
    if period.lower() in {"15m", "30m", "60m"}:
        return ["short_quick_v1", "main_wave_trend_v3", "ma_reversion_w_macd"]
    return ["main_wave_trend_v2", "main_wave_trend_v3", "short_swing_1_2d"]


def _short_quick_period_params(period: str) -> dict[str, float | int]:
    if period.lower() == "15m":
        return {"max_hold_bars": 16, "target_pct": 0.018, "stop_loss_pct": 0.012, "min_volume_ratio": 1.15}
    if period.lower() == "30m":
        return {"max_hold_bars": 12, "target_pct": 0.025, "stop_loss_pct": 0.018, "min_volume_ratio": 1.2}
    return {"max_hold_bars": 8, "target_pct": 0.035, "stop_loss_pct": 0.022, "min_volume_ratio": 1.25}


def _main_wave_period_params(period: str) -> dict[str, float | int]:
    holding_limit = _main_wave_holding_limit_days(period)
    if period.lower() in {"15m", "30m", "60m"}:
        return {
            "max_holding_days": holding_limit,
            "long_ma_fast_window": 34,
            "long_ma_slow_window": 55,
            "min_setup_bars": 65,
            "breakout_lookback": 34,
            "support_tolerance": 0.03,
            "reclaim_volume_multiplier": 0.9,
            "intraday_mode": True,
        }
    return {}


def _is_main_wave_strategy(strategy: str) -> bool:
    return strategy in {"main_wave_trend_v2", "main_wave_trend_v3"}


@router.get("/main-wave/optimize")
def main_wave_optimize(
    symbol: str = "000001.SZ",
    period: str = "day",
    limit: int = 20000,
    min_closed_trades: int = 10,
) -> dict[str, object]:
    if period.lower() not in SIGNAL_PERIODS:
        return {
            "symbol": symbol,
            "period": period,
            "strategy": "main_wave_trend",
            "min_closed_trades": min(max(min_closed_trades, 1), 100),
            "rows": [],
            "best": None,
            "recommended": None,
        }
    safe_limit = min(max(limit, 1), 20000)
    safe_min_trades = min(max(min_closed_trades, 1), 100)
    rows = market_bars(symbol=symbol, limit=safe_limit, period=period)
    results = optimize_main_wave_trend(rows, min_closed_trades=safe_min_trades)
    recommended = next((row for row in results if bool(row["eligible"])), None)
    return {
        "symbol": symbol,
        "period": period,
        "strategy": "main_wave_trend",
        "min_closed_trades": safe_min_trades,
        "rows": results,
        "best": results[0] if results else None,
        "recommended": recommended,
    }


@router.get("/main-wave/scan")
def main_wave_scan(
    period: str = "day",
    limit: int = 20000,
    min_closed_trades: int = 10,
    max_symbols: int = 20,
) -> dict[str, object]:
    if period.lower() not in SIGNAL_PERIODS:
        return {
            "period": period,
            "strategy": "main_wave_trend",
            "min_closed_trades": min(max(min_closed_trades, 1), 100),
            "scanned": 0,
            "candidates": [],
        }
    safe_limit = min(max(limit, 1), 20000)
    safe_min_trades = min(max(min_closed_trades, 1), 100)
    symbols = _scan_symbols()[: min(max(max_symbols, 1), 80)]
    rows: list[dict[str, object]] = []
    for symbol in symbols:
        bars = market_bars(symbol=symbol, limit=safe_limit, period=period)
        results = optimize_main_wave_trend(bars, min_closed_trades=safe_min_trades)
        candidate = next((row for row in results if bool(row["candidate"])), None)
        if candidate is None:
            continue
        sector = _symbol_sector(symbol)
        rows.append({
            "symbol": symbol,
            "name": symbol_name(symbol),
            "sector_id": sector["id"],
            "sector_name": sector["name"],
            "sector_code": sector["code"],
            "period": period,
            "sort_reason": f"avg_return={float(candidate['average_return']):.4f};max_drawdown={float(candidate['max_drawdown']):.4f}",
            **candidate,
        })
    rows.sort(key=lambda row: (float(row["average_return"]), -float(row["max_drawdown"])), reverse=True)
    return {
        "period": period,
        "strategy": "main_wave_trend",
        "min_closed_trades": safe_min_trades,
        "scanned": len(symbols),
        "candidates": rows,
    }


def _ma_reversion_params(period: str) -> dict[str, float]:
    normalized = period.lower()
    if normalized == "30m":
        return {"deviation_threshold": -0.005, "support_distance": 0.03}
    if normalized == "60m":
        return {"deviation_threshold": 0.0, "support_distance": 0.03}
    return {}


def _scan_symbols() -> list[str]:
    rows: list[str] = []
    for group in MARKET_MONITOR_GROUPS:
        if group["mode"] == "sector":
            rows.extend(str(symbol) for symbol in group["symbols"])
    return list(dict.fromkeys(rows))


def _symbol_sector(symbol: str) -> dict[str, str]:
    for group in MARKET_MONITOR_GROUPS:
        if group["mode"] == "sector" and symbol in group["symbols"]:
            return {"id": str(group["id"]), "name": str(group["name"]), "code": str(group["code"])}
    return {"id": "", "name": "--", "code": "--"}


def _to_bar(row: dict[str, object]) -> Bar | None:
    trade_date = str(row.get("trade_date", ""))
    if " " in trade_date:
        return None
    try:
        parsed_date = date.fromisoformat(trade_date)
        return Bar(
            symbol=str(row["symbol"]),
            trade_date=parsed_date,
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
            volume=int(row["volume"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _format_signal(signal: Signal, bar: Bar, strategy: str) -> dict[str, object]:
    return {
        "symbol": signal.symbol,
        "time": bar.trade_date.isoformat(),
        "side": signal.side.value,
        "price": bar.close,
        "quantity": signal.quantity,
        "reason": signal.reason,
        "strategy": strategy,
    }


def _format_timed_signal(signal: object, strategy: str) -> dict[str, object]:
    row = {
        "symbol": getattr(signal, "symbol"),
        "time": getattr(signal, "time"),
        "side": getattr(signal, "side").value,
        "price": getattr(signal, "price"),
        "quantity": getattr(signal, "quantity"),
        "reason": getattr(signal, "reason"),
        "strategy": strategy,
    }
    quality_score = getattr(signal, "quality_score", None)
    quality_label = getattr(signal, "quality_label", None)
    if quality_score is not None:
        row["quality_score"] = quality_score
    if quality_label is not None:
        row["quality_label"] = quality_label
    return row


def _execution_status(signal: dict[str, object], orders: list[OrderRecord]) -> dict[str, object]:
    for order in orders:
        if (
            order.side == signal["side"]
            and order.quantity == signal["quantity"]
            and order.price is not None
            and float(order.price) == float(signal["price"])
        ):
            if order.status == "rejected" and order.reason == "risk rejected signal order":
                return {"execution_status": "risk_rejected", "order_id": order.id}
            if order.status == "filled":
                return {"execution_status": "executed", "order_id": order.id}
            return {"execution_status": order.status, "order_id": order.id}
    return {"execution_status": "pending", "order_id": None}
