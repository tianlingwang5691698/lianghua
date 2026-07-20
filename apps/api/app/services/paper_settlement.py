from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import FillRecord


SHANGHAI = ZoneInfo("Asia/Shanghai")


def t1_sellable_quantities(
    session: Session,
    symbols: list[str] | set[str],
    *,
    trade_date: date | None = None,
) -> dict[str, int]:
    requested = {symbol.upper() for symbol in symbols if symbol}
    if not requested:
        return {}
    current_date = trade_date or datetime.now(SHANGHAI).date()
    bought_before: dict[str, int] = {symbol: 0 for symbol in requested}
    sold_total: dict[str, int] = {symbol: 0 for symbol in requested}
    rows = session.query(FillRecord).filter(FillRecord.symbol.in_(requested)).all()
    for row in rows:
        symbol = row.symbol.upper()
        if row.side == "buy" and _shanghai_trade_date(row.created_at) < current_date:
            bought_before[symbol] += row.quantity
        elif row.side == "sell":
            sold_total[symbol] += row.quantity
    return {
        symbol: max(0, bought_before[symbol] - sold_total[symbol])
        for symbol in requested
    }


def _shanghai_trade_date(value: datetime | None) -> date:
    if value is None:
        return datetime.now(SHANGHAI).date()
    timestamp = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    return timestamp.astimezone(SHANGHAI).date()
