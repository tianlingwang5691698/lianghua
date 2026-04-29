from datetime import date

import pandas as pd
import pytest

from packages.data.akshare_provider import AkShareConfig, AkShareProvider


def test_akshare_provider_returns_empty_when_disabled() -> None:
    provider = AkShareProvider(AkShareConfig(enabled=False))

    assert provider.get_bars("000001.SZ") == []


def test_akshare_provider_requires_package_when_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = AkShareProvider(AkShareConfig(enabled=True))
    monkeypatch.setattr(
        "packages.data.akshare_provider.import_module",
        lambda _: (_ for _ in ()).throw(ModuleNotFoundError("akshare")),
    )

    with pytest.raises(RuntimeError, match="akshare package not installed"):
        provider.get_bars("000001.SZ")


def test_akshare_provider_maps_hist_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, str] = {}

    class FakeAkShare:
        @staticmethod
        def stock_zh_a_hist(
            symbol: str,
            period: str,
            start_date: str,
            end_date: str,
            adjust: str,
        ) -> pd.DataFrame:
            calls.update(
                {
                    "symbol": symbol,
                    "period": period,
                    "start_date": start_date,
                    "end_date": end_date,
                    "adjust": adjust,
                }
            )
            return pd.DataFrame(
                [
                    {
                        "日期": "2026-01-02",
                        "开盘": 10.0,
                        "最高": 11.0,
                        "最低": 9.5,
                        "收盘": 10.5,
                        "成交量": 12345,
                        "成交额": 129622.5,
                    }
                ]
            )

    monkeypatch.setattr("packages.data.akshare_provider.import_module", lambda _: FakeAkShare)
    provider = AkShareProvider(AkShareConfig(enabled=True, adjust="qfq"))

    bars = provider.get_bars("000001.SZ", date(2026, 1, 1), date(2026, 1, 3))

    assert calls == {
        "symbol": "000001",
        "period": "daily",
        "start_date": "20260101",
        "end_date": "20260103",
        "adjust": "qfq",
    }
    assert len(bars) == 1
    assert bars[0].symbol == "000001.SZ"
    assert bars[0].trade_date == date(2026, 1, 2)
    assert bars[0].close == 10.5
    assert bars[0].volume == 12345
    assert bars[0].amount == 129622.5


def test_akshare_provider_uses_default_date_range(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, str] = {}

    class FakeAkShare:
        @staticmethod
        def stock_zh_a_hist(
            symbol: str,
            period: str,
            start_date: str,
            end_date: str,
            adjust: str,
        ) -> pd.DataFrame:
            calls["start_date"] = start_date
            calls["end_date"] = end_date
            return pd.DataFrame([])

    monkeypatch.setattr("packages.data.akshare_provider.import_module", lambda _: FakeAkShare)

    AkShareProvider(AkShareConfig(enabled=True)).get_bars("600519.SH")

    assert calls["start_date"] == "19900101"
    assert len(calls["end_date"]) == 8
    assert calls["start_date"] < calls["end_date"]


def test_akshare_provider_reads_index_history(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, str] = {}

    class FakeAkShare:
        @staticmethod
        def stock_zh_index_daily_em(symbol: str) -> pd.DataFrame:
            calls["symbol"] = symbol
            return pd.DataFrame(
                [
                    {
                        "date": "2026-01-02",
                        "open": 3000,
                        "high": 3010,
                        "low": 2990,
                        "close": 3005,
                        "volume": 123456,
                        "amount": 370987654,
                    }
                ]
            )

    monkeypatch.setattr("packages.data.akshare_provider.import_module", lambda _: FakeAkShare)

    bars = AkShareProvider(AkShareConfig(enabled=True)).get_bars("000001.SH")

    assert calls == {"symbol": "sh000001"}
    assert bars[0].symbol == "000001.SH"
    assert bars[0].close == 3005.0
    assert bars[0].amount == 370987654.0


def test_akshare_provider_maps_minute_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, str] = {}

    class FakeAkShare:
        @staticmethod
        def stock_zh_a_hist_min_em(symbol: str, period: str, adjust: str) -> pd.DataFrame:
            calls.update({"symbol": symbol, "period": period, "adjust": adjust})
            return pd.DataFrame(
                [
                    {
                        "时间": "2026-04-27 10:00:00",
                        "开盘": 1400.0,
                        "最高": 1410.0,
                        "最低": 1399.0,
                        "收盘": 1405.0,
                        "成交量": 1234,
                        "成交额": 1733770.0,
                    }
                ]
            )

    monkeypatch.setattr("packages.data.akshare_provider.import_module", lambda _: FakeAkShare)

    bars = AkShareProvider(AkShareConfig(enabled=True)).get_minute_bars("600519.SH", period="30", limit=10)

    assert calls == {"symbol": "600519", "period": "30", "adjust": ""}
    assert bars == [
        {
            "symbol": "600519.SH",
            "trade_date": "2026-04-27 10:00:00",
            "open": 1400.0,
            "high": 1410.0,
            "low": 1399.0,
            "close": 1405.0,
            "volume": 1234,
            "amount": 1733770.0,
        }
    ]
