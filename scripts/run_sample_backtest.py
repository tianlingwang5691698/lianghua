from packages.backtest.costs import CostModel
from packages.backtest.engine import BacktestEngine
from packages.data.csv_loader import load_bars_from_csv
from packages.strategies.moving_average import MovingAverageCrossStrategy


bars = load_bars_from_csv("data/sample/000001.csv")
strategy = MovingAverageCrossStrategy(short_window=2, long_window=3, quantity=100)
zero_cost = CostModel(commission_rate=0, min_commission=0, sell_stamp_tax_rate=0, slippage_rate=0)
result = BacktestEngine(strategy, initial_cash=10000, cost_model=zero_cost).run(bars)

print(
    {
        "cash": result.cash,
        "market_value": result.market_value,
        "total_assets": result.total_assets,
        "return_rate": result.return_rate,
        "orders": len(result.orders),
    }
)
