from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider, _normal_symbol, _tencent_symbol


def test_tencent_quote_provider_returns_empty_when_disabled() -> None:
    provider = TencentQuoteProvider(TencentQuoteConfig(enabled=False))

    assert provider.get_quote("000001.SZ") == {}


def test_tencent_quote_provider_formats_beijing_symbols() -> None:
    assert _tencent_symbol("920476.BJ") == "bj920476"
    assert _normal_symbol("bj920476") == "920476.BJ"


def test_tencent_quote_provider_maps_batch_quotes(monkeypatch) -> None:
    def fake_urlopen(request, timeout: float):
        assert "sz000001,sh000001" in request.full_url
        return FakeResponse(
            'v_sz000001="51~平安银行~000001~11.49~11.52~11.50~1139242~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~20260430161418~-0.03~-0.26~11.60~11.46";'
            'v_sh000001="1~上证指数~000001~4112.16~4107.51~4107.30~656912728~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~0~20260430153039~4.64~0.11~4118.76~4100.97";'
        )

    monkeypatch.setattr("packages.data.tencent_quote_provider.urlopen", fake_urlopen)

    quotes = TencentQuoteProvider(TencentQuoteConfig(enabled=True)).get_quotes(["000001.SZ", "000001.SH"])

    assert quotes["000001.SZ"]["latest"] == 11.49
    assert quotes["000001.SZ"]["change_pct"] == -0.0026
    assert quotes["000001.SZ"]["volume"] == 1139242
    assert quotes["000001.SZ"]["latest_date"] == "2026-04-30"
    assert quotes["000001.SZ"]["latest_time"] == "2026-04-30 16:14:18"
    assert quotes["000001.SH"]["latest"] == 4112.16
    assert quotes["000001.SH"]["name"] == "上证指数"


def test_tencent_quote_provider_loads_daily_kline(monkeypatch) -> None:
    def fake_urlopen(request, timeout: float):
        assert "appstock/app/kline/kline" in request.full_url
        assert "sz000001%2Cday" in request.full_url
        return FakeResponse(
            '{"code":0,"msg":"","data":{"sz000001":{"day":['
            '["2026-04-29","11.40","11.50","11.60","11.30","10000","115000"],'
            '["2026-04-30","11.50","11.55","11.70","11.45","12000","138600"]'
            ']}}}'
        )

    monkeypatch.setattr("packages.data.tencent_quote_provider.urlopen", fake_urlopen)

    bars = TencentQuoteProvider(TencentQuoteConfig(enabled=True)).get_bars("000001.SZ")

    assert len(bars) == 2
    assert bars[-1].trade_date.isoformat() == "2026-04-30"
    assert bars[-1].close == 11.55
    assert bars[-1].amount == 138600


def test_tencent_quote_provider_loads_weekly_kline(monkeypatch) -> None:
    def fake_urlopen(request, timeout: float):
        assert "sz000001%2Cweek%2C%2C%2C250" in request.full_url
        return FakeResponse(
            '{"code":0,"msg":"","data":{"sz000001":{"week":['
            '["2026-04-24","11.10","11.50","11.70","11.00","50000","575000"],'
            '["2026-04-30","11.50","11.80","11.90","11.40","42000","495600"]'
            ']}}}'
        )

    monkeypatch.setattr("packages.data.tencent_quote_provider.urlopen", fake_urlopen)

    bars = TencentQuoteProvider(TencentQuoteConfig(enabled=True)).get_period_bars("000001.SZ", "week", limit=250)

    assert len(bars) == 2
    assert bars[-1].trade_date.isoformat() == "2026-04-30"
    assert bars[-1].close == 11.8
    assert bars[-1].amount == 495600


def test_tencent_quote_provider_loads_minute_kline(monkeypatch) -> None:
    def fake_urlopen(request, timeout: float):
        assert "appstock/app/kline/mkline" in request.full_url
        assert "sz000001%2Cm30%2C%2C%2C20000" in request.full_url
        return FakeResponse(
            '{"code":0,"msg":"","data":{"sz000001":{"m30":['
            '["202604301000","11.40","11.50","11.60","11.30","10000",{},"115000"],'
            '["202604301030","11.50","11.55","11.70","11.45","12000",{},"138600"]'
            ']}}}'
        )

    monkeypatch.setattr("packages.data.tencent_quote_provider.urlopen", fake_urlopen)

    bars = TencentQuoteProvider(TencentQuoteConfig(enabled=True)).get_minute_bars("000001.SZ", "30", 20000)

    assert bars == [
        {
            "symbol": "000001.SZ",
            "trade_date": "2026-04-30 10:00",
            "open": 11.4,
            "high": 11.6,
            "low": 11.3,
            "close": 11.5,
            "volume": 10000,
            "amount": 115000.0,
            "source": "tencent",
        },
        {
            "symbol": "000001.SZ",
            "trade_date": "2026-04-30 10:30",
            "open": 11.5,
            "high": 11.7,
            "low": 11.45,
            "close": 11.55,
            "volume": 12000,
            "amount": 138600.0,
            "source": "tencent",
        },
    ]


class FakeResponse:
    def __init__(self, payload: str):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self) -> bytes:
        return self.payload.encode("gbk")
