from __future__ import annotations

from dataclasses import dataclass
from http.client import RemoteDisconnected
import json
import time
from typing import Any
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class EastmoneySectorConfig:
    enabled: bool = False
    timeout: float = 8.0


class EastmoneySectorProvider:
    catalog_url = "https://push2delay.eastmoney.com/api/qt/clist/get"
    kline_url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"

    def __init__(self, config: EastmoneySectorConfig | None = None) -> None:
        self.config = config or EastmoneySectorConfig()

    def get_catalog(self, kind: str = "all") -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        kinds = [kind] if kind in {"industry", "concept"} else ["industry", "concept"]
        rows: list[dict[str, object]] = []
        seen: set[tuple[str, str]] = set()
        for current_kind in kinds:
            page = 1
            while True:
                data = self._catalog_page(current_kind, page)
                items = list(data.get("diff") or [])
                for item in items:
                    code = str(item.get("f12") or "")
                    name = str(item.get("f14") or "")
                    key = (current_kind, code)
                    if not code or not name or key in seen:
                        continue
                    seen.add(key)
                    rows.append(
                        {
                            "code": code,
                            "name": name,
                            "kind": current_kind,
                            "change_pct": _optional_float(item.get("f3")),
                        }
                    )
                if page * 100 >= int(data.get("total") or 0) or not items:
                    break
                page += 1
        return rows

    def get_constituents(self, code: str, limit: int = 500) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        rows: list[dict[str, object]] = []
        page = 1
        page_size = 100
        while len(rows) < limit:
            params = {
                "pn": str(page),
                "pz": str(page_size),
                "po": "1",
                "np": "1",
                "fltt": "2",
                "invt": "2",
                "fid": "f3",
                "fs": f"b:{code.upper()}",
                "fields": "f12,f14,f13,f2,f3,f5",
            }
            payload = self._get_json(f"{self.catalog_url}?{urlencode(params)}")
            data = dict(payload.get("data") or {})
            items = list(data.get("diff") or [])
            for item in items:
                stock_code = str(item.get("f12") or "")
                symbol = _stock_symbol(stock_code, item.get("f13"))
                if not symbol:
                    continue
                rows.append(
                    {
                        "symbol": symbol,
                        "code": stock_code,
                        "name": str(item.get("f14") or stock_code),
                        "market": item.get("f13"),
                        "source": "eastmoney_sector",
                        "block_code": code.upper(),
                        "latest": _optional_float(item.get("f2")),
                        "change_pct": _optional_float(item.get("f3")),
                        "volume": _optional_float(item.get("f5")),
                    }
                )
                if len(rows) >= limit:
                    break
            if page * page_size >= int(data.get("total") or 0) or not items:
                break
            page += 1
        return rows

    def _catalog_page(self, kind: str, page: int) -> dict[str, Any]:
        params = {
            "pn": str(page),
            "pz": "100",
            "po": "1",
            "np": "1",
            "fltt": "2",
            "invt": "2",
            "fid": "f3",
            "fs": "m:90+t:2" if kind == "industry" else "m:90+t:3",
            "fields": "f12,f14,f3",
        }
        payload = self._get_json(f"{self.catalog_url}?{urlencode(params)}")
        return dict(payload.get("data") or {})

    def get_bars(self, code: str, period: str = "5m", limit: int = 180) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        params = {
            "secid": f"90.{code.upper()}",
            "klt": {"day": "101", "week": "102", "month": "103"}.get(period, period.removesuffix("m")),
            "fqt": "1",
            "lmt": str(min(max(limit, 100), 2000)),
            "end": "20500101",
            "iscca": "1",
            "fields1": "f1,f2,f3,f4,f5,f6,f7,f8",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        }
        payload = self._get_json(f"{self.kline_url}?{urlencode(params)}")
        data = payload.get("data") or {}
        name = str(data.get("name") or code)
        return [_parse_bar(code, name, row) for row in (data.get("klines") or [])]

    def _get_json(self, url: str) -> dict[str, Any]:
        request = Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Accept": "application/json,text/plain,*/*",
                "Referer": "https://quote.eastmoney.com/",
            },
        )
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                with urlopen(request, timeout=self.config.timeout) as response:
                    return json.loads(response.read().decode("utf-8"))
            except (RemoteDisconnected, TimeoutError, URLError) as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(0.2 * (attempt + 1))
        raise RuntimeError(f"eastmoney sector request failed: {last_error}")


def _parse_bar(code: str, name: str, value: object) -> dict[str, object]:
    row = str(value).split(",")
    return {
        "symbol": code,
        "name": name,
        "trade_date": row[0],
        "open": float(row[1]),
        "close": float(row[2]),
        "high": float(row[3]),
        "low": float(row[4]),
        "volume": int(float(row[5])),
        "amount": float(row[6]) if row[6] else None,
    }


def _optional_float(value: object) -> float | None:
    if value in (None, "", "-"):
        return None
    return float(value)


def _stock_symbol(code: str, market: object) -> str:
    if not code:
        return ""
    if code.startswith(("4", "8", "9")):
        return f"{code}.BJ"
    return f"{code}.SH" if str(market) == "1" else f"{code}.SZ"
