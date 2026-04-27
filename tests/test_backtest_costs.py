from packages.backtest.costs import CostModel
from packages.core.entities import Side


def test_cost_model_applies_buy_slippage_and_min_commission() -> None:
    cost_model = CostModel(commission_rate=0.0003, min_commission=5, slippage_rate=0.001)

    price = cost_model.execution_price(Side.BUY, 10)

    assert price == 10.009999999999998
    assert cost_model.fees(Side.BUY, 100, price) == 5


def test_cost_model_applies_sell_stamp_tax() -> None:
    cost_model = CostModel(min_commission=0, sell_stamp_tax_rate=0.001, slippage_rate=0)

    assert cost_model.fees(Side.SELL, 100, 10) == 1.3
