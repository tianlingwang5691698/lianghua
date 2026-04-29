from datetime import date
import json

from packages.data.eastmoney_provider import EastmoneyConfig, EastmoneyProvider


def test_eastmoney_provider_returns_empty_when_disabled() -> None:
    provider = EastmoneyProvider(EastmoneyConfig(enabled=False))

    assert provider.get_bars("000001.SZ") == []


def test_eastmoney_provider_maps_daily_rows(monkeypatch) -> None:
    calls: list[str] = []

    def fake_urlopen(request, timeout: float):
        calls.append(request.full_url)
        return FakeResponse({
            "data": {
                "klines": [
                    "2026-01-02,10.00,10.50,11.00,9.50,12345,129622.5,0,0,0,0",
                ]
            }
        })

    monkeypatch.setattr("packages.data.eastmoney_provider.urlopen", fake_urlopen)

    bars = EastmoneyProvider(EastmoneyConfig(enabled=True, adjust="qfq")).get_bars("000001.SZ", date(2026, 1, 1), date(2026, 1, 3))

    assert "secid=0.000001" in calls[0]
    assert "klt=101" in calls[0]
    assert "fqt=1" in calls[0]
    assert "beg=20260101" in calls[0]
    assert bars[0].symbol == "000001.SZ"
    assert bars[0].trade_date == date(2026, 1, 2)
    assert bars[0].close == 10.5
    assert bars[0].volume == 12345
    assert bars[0].amount == 129622.5


def test_eastmoney_provider_maps_minute_rows(monkeypatch) -> None:
    def fake_urlopen(request, timeout: float):
        url = request.full_url
        assert "secid=1.600519" in url
        assert "klt=30" in url
        return FakeResponse({
            "data": {
                "klines": [
                    "2026-04-27 10:00,1400.0,1405.0,1410.0,1399.0,1234,1733770.0,0,0,0,0",
                ]
            }
        })

    monkeypatch.setattr("packages.data.eastmoney_provider.urlopen", fake_urlopen)

    bars = EastmoneyProvider(EastmoneyConfig(enabled=True)).get_minute_bars("600519.SH", "30", 10)

    assert bars == [
        {
            "symbol": "600519.SH",
            "trade_date": "2026-04-27 10:00",
            "open": 1400.0,
            "high": 1410.0,
            "low": 1399.0,
            "close": 1405.0,
            "volume": 1234,
            "amount": 1733770.0,
        }
    ]


def test_eastmoney_provider_maps_quote(monkeypatch) -> None:
    def fake_urlopen(request, timeout: float):
        url = request.full_url
        assert "push2.eastmoney.com" in url
        assert "secid=0.000001" in url
        return FakeResponse({
            "data": {
                "f43": 1152,
                "f44": 1154,
                "f45": 1139,
                "f46": 1143,
                "f47": 1378423,
                "f48": 1583294868.98,
                "f58": "平安银行",
                "f60": 1146,
                "f170": 52,
            }
        })

    monkeypatch.setattr("packages.data.eastmoney_provider.urlopen", fake_urlopen)

    quote = EastmoneyProvider(EastmoneyConfig(enabled=True)).get_quote("000001.SZ")

    assert quote["latest"] == 11.52
    assert quote["high"] == 11.54
    assert quote["low"] == 11.39
    assert quote["open"] == 11.43
    assert quote["change_pct"] == 0.0052
    assert quote["volume"] == 1378423
    assert quote["source"] == "eastmoney"
    assert quote["name"] == "平安银行"


class FakeResponse:
    def __init__(self, payload: dict):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")
