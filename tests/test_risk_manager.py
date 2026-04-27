from packages.core.entities import Order, Side
from packages.risk.basic import BasicRiskManager, RiskConfig, RiskContext


def test_risk_rejects_manual_stop() -> None:
    risk = BasicRiskManager(config=RiskConfig(manual_stop=True))

    assert not risk.approve(Order("000001.SZ", Side.BUY, 100, 10))


def test_risk_rejects_live_when_disabled() -> None:
    risk = BasicRiskManager(config=RiskConfig(trading_mode="live", live_trading_enabled=False))

    assert not risk.approve(Order("000001.SZ", Side.BUY, 100, 10))


def test_risk_rejects_order_over_limit() -> None:
    risk = BasicRiskManager(config=RiskConfig(max_order_quantity=50))

    assert not risk.approve(Order("000001.SZ", Side.BUY, 100, 10))


def test_risk_rejects_single_position_over_limit() -> None:
    risk = BasicRiskManager(config=RiskConfig(max_single_position_ratio=0.1))
    context = RiskContext(total_assets=10000, current_symbol_market_value={"000001.SZ": 900})

    assert not risk.approve(Order("000001.SZ", Side.BUY, 20, 10), context)


def test_risk_rejects_total_position_over_limit() -> None:
    risk = BasicRiskManager(config=RiskConfig(max_total_position_ratio=0.5))
    context = RiskContext(total_assets=10000, current_total_market_value=4900)

    assert not risk.approve(Order("000001.SZ", Side.BUY, 20, 10), context)


def test_risk_rejects_daily_loss_limit() -> None:
    risk = BasicRiskManager(config=RiskConfig(daily_loss_limit=0.03))
    context = RiskContext(total_assets=10000, daily_pnl=-300)

    assert not risk.approve(Order("000001.SZ", Side.BUY, 10, 10), context)
