from packages.data.csv_loader import load_bars_from_csv


def test_load_bars_from_csv() -> None:
    bars = load_bars_from_csv("data/sample/000001.csv")

    assert len(bars) == 5
    assert bars[0].symbol == "000001.SZ"
    assert bars[-1].close == 13
