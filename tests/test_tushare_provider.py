from packages.data.tushare_provider import TushareConfig, TushareProvider


def test_tushare_provider_returns_empty_when_disabled() -> None:
    provider = TushareProvider(TushareConfig(enabled=False))

    assert provider.get_bars("000001.SZ") == []
