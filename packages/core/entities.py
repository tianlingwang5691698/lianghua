from dataclasses import dataclass
from datetime import date
from enum import Enum


class Side(str, Enum):
    BUY = "buy"
    SELL = "sell"


class OrderStatus(str, Enum):
    NEW = "new"
    FILLED = "filled"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Bar:
    symbol: str
    trade_date: date
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float | None = None


@dataclass(frozen=True)
class Signal:
    symbol: str
    side: Side
    quantity: int
    reason: str


@dataclass(frozen=True)
class Order:
    symbol: str
    side: Side
    quantity: int
    price: float | None = None


@dataclass(frozen=True)
class Fill:
    symbol: str
    side: Side
    quantity: int
    price: float


@dataclass(frozen=True)
class BrokerOrderResult:
    order: Order
    status: OrderStatus
    fill: Fill | None = None
    message: str = ""


@dataclass
class Position:
    symbol: str
    quantity: int = 0
    avg_cost: float = 0.0
