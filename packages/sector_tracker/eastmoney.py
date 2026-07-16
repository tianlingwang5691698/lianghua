from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class EastmoneySectorConfig:
    enabled: bool = False
    timeout: float = 8.0


class EastmoneySectorProvider:
    catalog_url = "https://push2.eastmoney.com/api/qt/clist/get"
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
            params = {
                "pn": "1",
                "pz": "1000",
                "po": "1",
                "np": "1",
                "fltt": "2",
                "invt": "2",
                "fid": "f3",
                "fs": "m:90+t:2" if current_kind == "industry" else "m:90+t:3",
                "fields": "f12,f14,f3",
            }
            payload = self._get_json(f"{self.catalog_url}?{urlencode(params)}")
            for item in ((payload.get("data") or {}).get("diff") or []):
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
        return rows

    def get_bars(self, code: str, period: str = "5m", limit: int = 180) -> list[dict[str, object]]:
        if not self.config.enabled:
            return []
        params = {
            "secid": f"90.{code.upper()}",
            "klt": period.removesuffix("m"),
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
        with urlopen(request, timeout=self.config.timeout) as response:
            return json.loads(response.read().decode("utf-8"))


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
