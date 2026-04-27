from packages.core.entities import Order, Side
from packages.risk.basic import BasicRiskManager, RiskConfig


def test_risk_rejects_manual_stop() -> None:
    risk = BasicRiskManager(config=RiskConfig(manual_stop=True))

    assert not risk.approve(Order("000001.SZ", Side.BUY, 100, 10))


def test_risk_rejects_live_when_disabled() -> None:
    risk = BasicRiskManager(config=RiskConfig(trading_mode="live", live_trading_enabled=False))

    assert not risk.approve(Order("000001.SZ", Side.BUY, 100, 10))


def test_risk_rejects_order_over_limit() -> None:
    risk = BasicRiskManager(config=RiskConfig(max_order_quantity=50))

    assert not risk.approve(Order("000001.SZ", Side.BUY, 100, 10))
