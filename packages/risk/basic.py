from dataclasses import dataclass

from packages.core.entities import Order


@dataclass(frozen=True)
class RiskConfig:
    max_order_quantity: int = 10000
    live_trading_enabled: bool = False
    manual_stop: bool = False
    trading_mode: str = "paper"


class BasicRiskManager:
    def __init__(self, max_order_quantity: int = 10000, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig(max_order_quantity=max_order_quantity)

    def approve(self, order: Order) -> bool:
        if self.config.manual_stop:
            return False
        if self.config.trading_mode == "live" and not self.config.live_trading_enabled:
            return False
        return 0 < order.quantity <= self.config.max_order_quantity
