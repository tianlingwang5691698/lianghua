import csv
from datetime import date
from pathlib import Path

from packages.core.entities import Bar


REQUIRED_COLUMNS = {"symbol", "trade_date", "open", "high", "low", "close", "volume"}


def load_bars_from_csv(path: str | Path) -> list[Bar]:
    with Path(path).open(newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None or not REQUIRED_COLUMNS.issubset(reader.fieldnames):
            raise ValueError(f"csv must contain columns: {sorted(REQUIRED_COLUMNS)}")

        bars = [
            Bar(
                symbol=row["symbol"],
                trade_date=date.fromisoformat(row["trade_date"]),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=int(row["volume"]),
                amount=float(row["amount"]) if row.get("amount") else None,
            )
            for row in reader
        ]

    return sorted(bars, key=lambda bar: (bar.trade_date, bar.symbol))
