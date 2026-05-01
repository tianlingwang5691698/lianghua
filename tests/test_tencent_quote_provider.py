from packages.data.tencent_quote_provider import TencentQuoteConfig, TencentQuoteProvider


def test_tencent_quote_provider_returns_empty_when_disabled() -> None:
    provider = TencentQuoteProvider(TencentQuoteConfig(enabled=False))

    assert provider.get_quote("000001.SZ") == {}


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
    assert quotes["000001.SH"]["latest"] == 4112.16
    assert quotes["000001.SH"]["name"] == "上证指数"


class FakeResponse:
    def __init__(self, payload: str):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self) -> bytes:
        return self.payload.encode("gbk")
