from packages.backtest.signal_performance import evaluate_signal_performance


def test_evaluate_signal_performance_pairs_buy_and_sell() -> None:
    result = evaluate_signal_performance([
        {"time": "2026-01-01", "side": "buy", "price": 10.0},
        {"time": "2026-01-02", "side": "sell", "price": 11.0},
        {"time": "2026-01-03", "side": "buy", "price": 10.0},
        {"time": "2026-01-04", "side": "sell", "price": 9.0},
    ])

    assert result["closed_trades"] == 2
    assert result["open_trades"] == 0
    assert result["win_rate"] == 0.5
    assert result["average_return"] == 0.0
    assert result["profit_factor"] == 1.0
    assert result["max_drawdown"] > 0
    assert result["average_holding_days"] == 1.0
    assert result["trades"][0]["return_rate"] == 0.1
    assert result["trades"][0]["holding_days"] == 1.0
    assert result["trades"][0]["entry_reason"] == ""
    assert result["trades"][0]["exit_reason"] == ""
    assert result["equity_curve"][0]["equity"] == 1.1
    assert result["equity_curve"][1]["drawdown"] > 0


def test_evaluate_signal_performance_counts_open_and_ignored_sells() -> None:
    result = evaluate_signal_performance([
        {"time": "2026-01-01", "side": "sell", "price": 11.0},
        {"time": "2026-01-02", "side": "buy", "price": 10.0},
    ])

    assert result["closed_trades"] == 0
    assert result["open_trades"] == 1
    assert result["ignored_sells"] == 1
