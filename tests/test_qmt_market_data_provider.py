import pytest

from packages.data.qmt_provider import QmtMarketDataConfig, QmtMarketDataProvider


def test_qmt_market_data_provider_returns_empty_when_disabled() -> None:
    provider = QmtMarketDataProvider(QmtMarketDataConfig(enabled=False))

    assert provider.get_bars("000001.SZ") == []
    assert provider.get_realtime_quote("000001.SZ") == {}


def test_qmt_market_data_provider_reports_configured_state() -> None:
    provider = QmtMarketDataProvider(QmtMarketDataConfig(account_id="paper", client_path="/opt/qmt"))

    assert provider.is_configured() is True


def test_qmt_market_data_provider_refuses_enabled_stub() -> None:
    provider = QmtMarketDataProvider(QmtMarketDataConfig(enabled=True))

    with pytest.raises(NotImplementedError, match="qmt market data adapter not implemented"):
        provider.get_bars("000001.SZ")
