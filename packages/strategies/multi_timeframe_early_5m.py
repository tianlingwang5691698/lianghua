from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from packages.core.entities import Side


@dataclass(frozen=True)
class MultiTimeframeEarly5mSignal:
    symbol: str
    time: str
    side: Side
    price: float
    quantity: int
    reason: str
    quality_score: float | None = None
    quality_label: str | None = None


@dataclass(frozen=True)
class _Row:
    symbol: str
    time: str
    open: float
    high: float
    low: float
    close: float
    volume: float


def multi_timeframe_early_5m_signals(
    rows: list[dict[str, Any]],
    *,
    quantity: int = 100,
    compression_window: int = 20,
    max_compression_pct: float = 0.18,
    min_momentum_6_pct: float = 0.0,
    min_volume_ratio: float = 0.75,
    breakout_lookback: int = 20,
    min_breakout_pct: float = 0.0,
    require_platform_breakout: bool = False,
    require_breakout_retest: bool = False,
    retest_lookback: int = 8,
    retest_tolerance_pct: float = 0.012,
    min_retest_rebound_pct: float = 0.004,
    min_close_position: float = 0.55,
    target_pct: float = 0.028,
    stop_loss_pct: float = 0.014,
    trailing_activation_pct: float = 0.018,
    trailing_giveback_pct: float = 0.010,
    early_failure_bars: int = 6,
    early_failure_return_pct: float = -0.006,
    max_hold_bars: int = 36,
) -> list[MultiTimeframeEarly5mSignal]:
    bars = [row for row in (_to_row(item) for item in rows) if row is not None]
    min_bars = max(45, compression_window + 20)
    if len(bars) < min_bars:
        return []

    closes = [bar.close for bar in bars]
    volumes = [bar.volume for bar in bars]
    ma7 = _sma(closes, 7)
    ma13 = _sma(closes, 13)
    ma34 = _sma(closes, 34)
    volume_ma = _sma(volumes, 20)
    hist = _macd_hist(closes)
    output: list[MultiTimeframeEarly5mSignal] = []
    in_position = False
    entry_price = 0.0
    entry_index = 0
    peak_price = 0.0

    for index in range(min_bars - 1, len(bars)):
        bar = bars[index]
        if not _has_values((index, index - 1, index - 2, index - 6), ma7, ma13, ma34, volume_ma):
            continue
        if not in_position and _entry_ok(
            bars,
            index,
            ma7,
            ma13,
            ma34,
            volume_ma,
            hist,
            compression_window,
            max_compression_pct,
            min_momentum_6_pct,
            min_volume_ratio,
            breakout_lookback,
            min_breakout_pct,
            require_platform_breakout,
            require_breakout_retest,
            retest_lookback,
            retest_tolerance_pct,
            min_retest_rebound_pct,
            min_close_position,
        ):
            score = _entry_score(bars, index, ma7, ma13, volume_ma, hist, compression_window, breakout_lookback)
            output.append(MultiTimeframeEarly5mSignal(
                symbol=bar.symbol,
                time=bar.time,
                side=Side.BUY,
                price=bar.close,
                quantity=quantity,
                reason="5m early stabilization: MA7/13 reclaim with MACD recovery after compression",
                quality_score=score,
                quality_label="5m_early_start",
            ))
            in_position = True
            entry_price = bar.close
            peak_price = bar.close
            entry_index = index
            continue

        if in_position:
            peak_price = max(peak_price, bar.high, bar.close)
            target_price = entry_price * (1 + target_pct)
            stop_price = entry_price * (1 - stop_loss_pct)
            trailing_price = peak_price * (1 - trailing_giveback_pct)
            if bar.high >= target_price:
                output.append(_sell(bar, target_price, quantity, "5m early target reached"))
                in_position = False
            elif bar.low <= stop_price:
                output.append(_sell(bar, stop_price, quantity, "5m early stop loss"))
                in_position = False
            elif peak_price / entry_price - 1 >= trailing_activation_pct and bar.close <= trailing_price:
                output.append(_sell(bar, bar.close, quantity, "5m early trailing stop"))
                in_position = False
            elif index - entry_index >= early_failure_bars and bar.close / entry_price - 1 <= early_failure_return_pct:
                output.append(_sell(bar, bar.close, quantity, "5m early failure exit"))
                in_position = False
            elif index - entry_index >= max_hold_bars:
                output.append(_sell(bar, bar.close, quantity, "5m early time stop"))
                in_position = False

    return output


def _entry_ok(
    bars: list[_Row],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    ma34: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
    compression_window: int,
    max_compression_pct: float,
    min_momentum_6_pct: float,
    min_volume_ratio: float,
    breakout_lookback: int,
    min_breakout_pct: float,
    require_platform_breakout: bool,
    require_breakout_retest: bool,
    retest_lookback: int,
    retest_tolerance_pct: float,
    min_retest_rebound_pct: float,
    min_close_position: float,
) -> bool:
    bar = bars[index]
    previous = bars[index - 1]
    ma7_value = float(ma7[index] or 0)
    ma13_value = float(ma13[index] or 0)
    ma34_value = float(ma34[index] or 0)
    volume_ma_value = float(volume_ma[index] or 0)
    if min(ma7_value, ma13_value, ma34_value, volume_ma_value, bar.close) <= 0:
        return False
    compression = _range_pct([row.close for row in bars[index + 1 - compression_window : index + 1]])
    momentum_6 = bar.close / bars[index - 6].close - 1 if bars[index - 6].close > 0 else 0.0
    reclaim = bar.close > ma7_value > ma13_value and ma13_value >= ma34_value * 0.985
    fresh_reclaim = previous.close <= float(ma7[index - 1] or 0) * 1.004 or bars[index - 1].low <= float(ma13[index - 1] or 0) * 1.01
    macd_recover = hist[index] > hist[index - 1] > min(hist[index - 5:index]) and hist[index] > -bar.close * 0.006
    volume_ratio = bar.volume / volume_ma_value
    previous_high = max(row.high for row in bars[index - breakout_lookback : index])
    breakout = bar.close >= previous_high * (1 + min_breakout_pct)
    retest = _breakout_retest_ok(
        bars,
        index,
        breakout_lookback=breakout_lookback,
        min_breakout_pct=min_breakout_pct,
        retest_lookback=retest_lookback,
        retest_tolerance_pct=retest_tolerance_pct,
        min_retest_rebound_pct=min_retest_rebound_pct,
    )
    close_position = (bar.close - bar.low) / (bar.high - bar.low) if bar.high > bar.low else 0.0
    return (
        reclaim
        and fresh_reclaim
        and macd_recover
        and momentum_6 >= min_momentum_6_pct
        and compression <= max_compression_pct
        and volume_ratio >= min_volume_ratio
        and (not require_platform_breakout or breakout)
        and (not require_breakout_retest or retest)
        and close_position >= min_close_position
    )


def _breakout_retest_ok(
    bars: list[_Row],
    index: int,
    *,
    breakout_lookback: int,
    min_breakout_pct: float,
    retest_lookback: int,
    retest_tolerance_pct: float,
    min_retest_rebound_pct: float,
) -> bool:
    earliest = max(breakout_lookback, index - retest_lookback)
    breakout_candidates: list[tuple[int, float]] = []
    for candidate_index in range(earliest, index):
        prior_high = max(row.high for row in bars[candidate_index - breakout_lookback : candidate_index])
        if bars[candidate_index].close >= prior_high * (1 + min_breakout_pct):
            breakout_candidates.append((candidate_index, prior_high))
    if not breakout_candidates:
        return False
    breakout_index, breakout_level = breakout_candidates[-1]
    if index - breakout_index < 2:
        return False
    after_breakout = bars[breakout_index + 1 : index + 1]
    if not after_breakout:
        return False
    retest_low = min(row.low for row in after_breakout)
    held_platform = retest_low >= breakout_level * (1 - retest_tolerance_pct)
    pulled_back = any(row.low <= breakout_level * (1 + retest_tolerance_pct) for row in after_breakout[:-1])
    rebound = bars[index].close / retest_low - 1 if retest_low > 0 else 0.0
    return held_platform and pulled_back and rebound >= min_retest_rebound_pct and bars[index].close >= breakout_level


def _entry_score(
    bars: list[_Row],
    index: int,
    ma7: list[float | None],
    ma13: list[float | None],
    volume_ma: list[float | None],
    hist: list[float],
    compression_window: int,
    breakout_lookback: int,
) -> float:
    bar = bars[index]
    compression = _range_pct([row.close for row in bars[index + 1 - compression_window : index + 1]])
    momentum_6 = bar.close / bars[index - 6].close - 1 if bars[index - 6].close > 0 else 0.0
    volume_ratio = bar.volume / float(volume_ma[index] or 1)
    ma_gap = bar.close / float(ma13[index] or bar.close) - 1
    hist_lift = hist[index] - min(hist[index - 5:index])
    previous_high = max(row.high for row in bars[index - breakout_lookback : index])
    breakout_pct = bar.close / previous_high - 1 if previous_high > 0 else 0.0
    return round(50 + momentum_6 * 280 + min(volume_ratio, 3.0) * 5 + max(0.0, 1 - compression / 0.18) * 12 + ma_gap * 100 + hist_lift * 8 + max(breakout_pct, 0.0) * 180, 4)


def _sell(bar: _Row, price: float, quantity: int, reason: str) -> MultiTimeframeEarly5mSignal:
    return MultiTimeframeEarly5mSignal(
        symbol=bar.symbol,
        time=bar.time,
        side=Side.SELL,
        price=price,
        quantity=quantity,
        reason=reason,
    )


def _to_row(row: dict[str, Any]) -> _Row | None:
    try:
        return _Row(
            symbol=str(row["symbol"]),
            time=str(row.get("trade_date") or row.get("time")),
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
            volume=float(row.get("volume") or 0),
        )
    except (KeyError, TypeError, ValueError):
        return None


def _sma(values: list[float], window: int) -> list[float | None]:
    output: list[float | None] = []
    for index in range(len(values)):
        if index + 1 < window:
            output.append(None)
        else:
            window_values = values[index + 1 - window : index + 1]
            output.append(sum(window_values) / window)
    return output


def _ema(values: list[float], period: int) -> list[float]:
    multiplier = 2 / (period + 1)
    output: list[float] = []
    for index, value in enumerate(values):
        output.append(value if index == 0 else value * multiplier + output[index - 1] * (1 - multiplier))
    return output


def _macd_hist(closes: list[float]) -> list[float]:
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    dif = [short - long for short, long in zip(ema12, ema26)]
    dea = _ema(dif, 9)
    return [(dif_value - dea_value) * 2 for dif_value, dea_value in zip(dif, dea)]


def _range_pct(values: list[float]) -> float:
    low = min(values) if values else 0.0
    high = max(values) if values else 0.0
    return high / low - 1 if low > 0 else 1.0


def _has_values(indexes: tuple[int, ...], *series: list[float | None]) -> bool:
    for row in series:
        for index in indexes:
            if row[index] is None:
                return False
    return True
