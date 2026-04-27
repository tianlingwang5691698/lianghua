from dataclasses import dataclass

from packages.core.entities import Side


@dataclass(frozen=True)
class CostModel:
    commission_rate: float = 0.0003
    min_commission: float = 5.0
    sell_stamp_tax_rate: float = 0.0005
    slippage_rate: float = 0.0002

    def execution_price(self, side: Side, close_price: float) -> float:
        multiplier = 1 + self.slippage_rate if side == Side.BUY else 1 - self.slippage_rate
        return close_price * multiplier

    def fees(self, side: Side, quantity: int, price: float) -> float:
        amount = quantity * price
        commission = max(amount * self.commission_rate, self.min_commission)
        stamp_tax = amount * self.sell_stamp_tax_rate if side == Side.SELL else 0.0
        return commission + stamp_tax
