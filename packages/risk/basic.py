from dataclasses import dataclass, field

from packages.core.entities import Order, Side


@dataclass(frozen=True)
class RiskConfig:
    max_order_quantity: int = 10000
    live_trading_enabled: bool = False
    manual_stop: bool = False
    trading_mode: str = "paper"
    max_single_position_ratio: float = 0.2
    max_total_position_ratio: float = 0.8
    daily_loss_limit: float = 0.03


@dataclass(frozen=True)
class RiskContext:
    total_assets: float = 0.0
    current_total_market_value: float = 0.0
    current_symbol_market_value: dict[str, float] = field(default_factory=dict)
    daily_pnl: float = 0.0


class BasicRiskManager:
    def __init__(self, max_order_quantity: int = 10000, config: RiskConfig | None = None) -> None:
        self.config = config or RiskConfig(max_order_quantity=max_order_quantity)

    def approve(self, order: Order, context: RiskContext | None = None) -> bool:
        if self.config.manual_stop:
            return False
        if self.config.trading_mode == "live" and not self.config.live_trading_enabled:
            return False
        if not 0 < order.quantity <= self.config.max_order_quantity:
            return False
        if context is None or order.price is None:
            return True
        if self._daily_loss_exceeded(context):
            return False
        if order.side == Side.BUY:
            return self._position_limits_ok(order, context)
        return True

    def _daily_loss_exceeded(self, context: RiskContext) -> bool:
        if context.total_assets <= 0:
            return False
        return context.daily_pnl <= -context.total_assets * self.config.daily_loss_limit

    def _position_limits_ok(self, order: Order, context: RiskContext) -> bool:
        if context.total_assets <= 0 or order.price is None:
            return True
        order_value = order.quantity * order.price
        symbol_value = context.current_symbol_market_value.get(order.symbol, 0.0) + order_value
        total_value = context.current_total_market_value + order_value
        if symbol_value > context.total_assets * self.config.max_single_position_ratio:
            return False
        if total_value > context.total_assets * self.config.max_total_position_ratio:
            return False
        return True
