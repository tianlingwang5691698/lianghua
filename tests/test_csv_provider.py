from datetime import date

from packages.data.csv_provider import CsvMarketDataProvider


def test_csv_market_data_provider_filters_symbol_and_date() -> None:
    provider = CsvMarketDataProvider("data/sample")

    bars = provider.get_bars("000001", start=date(2026, 1, 2), end=date(2026, 1, 3))

    assert len(bars) == 2
    assert {bar.symbol for bar in bars} == {"000001.SZ"}


def test_csv_market_data_provider_accepts_exchange_suffix_for_file_lookup() -> None:
    provider = CsvMarketDataProvider("data/sample")

    bars = provider.get_bars("000001.SZ", start=date(2026, 1, 4), end=date(2026, 1, 4))

    assert len(bars) == 1
    assert bars[0].symbol == "000001.SZ"
