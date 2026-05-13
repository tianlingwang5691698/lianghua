from packages.strategies.main_wave_start_60m import main_wave_start_60m_signals


def make_rows(closes: list[float], volumes: list[float] | None = None) -> list[dict[str, object]]:
    volumes = volumes or [1000.0 for _ in closes]
    rows = []
    for index, close in enumerate(closes):
        rows.append({
            "symbol": "300750.SZ",
            "trade_date": f"2026-01-{index // 4 + 1:02d} {9 + index % 4:02d}:30:00",
            "open": close * 0.995,
            "high": close * 1.004,
            "low": close * 0.985,
            "close": close,
            "volume": volumes[index],
        })
    return rows


def test_main_wave_start_buys_compressed_breakout_and_exits() -> None:
    trend = [10 + index * 0.05 for index in range(60)]
    base = [trend[-1] + 0.05 + (index % 2) * 0.03 for index in range(10)]
    breakout = [base[-1] * 1.04, base[-1] * 1.08, base[-1] * 1.12]
    closes = trend + base + breakout
    volumes = [1000.0 for _ in closes]
    volumes[-3] = 3000

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=10,
        compression_lookback=8,
        max_compression_pct=0.06,
        min_breakout_pct=0.004,
        min_volume_ratio=1.2,
        min_ma13_slope=0.0,
        min_ma34_slope=0.0,
        target_pct=0.06,
        stop_loss_pct=0.03,
    )

    assert [signal.side.value for signal in signals][:2] == ["buy", "sell"]
    assert "main wave start" in signals[0].reason


def test_main_wave_start_rejects_loose_base() -> None:
    closes = [10 + index * 0.03 for index in range(60)] + [11.2, 12.1, 11.3, 12.2, 11.4, 12.3, 11.5, 12.4, 12.8]
    volumes = [1000.0 for _ in closes]
    volumes[-1] = 2600

    signals = main_wave_start_60m_signals(
        make_rows(closes, volumes),
        breakout_lookback=8,
        compression_lookback=8,
        max_compression_pct=0.03,
        min_volume_ratio=1.1,
    )

    assert signals == []
