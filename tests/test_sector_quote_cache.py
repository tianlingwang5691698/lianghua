from app.services.sector_quote_cache import SectorQuoteCache


class RecordingProvider:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[list[str]] = []

    def get_quotes(self, symbols: list[str]) -> dict[str, dict[str, object]]:
        self.calls.append(symbols)
        if self.fail:
            raise RuntimeError("rate limited")
        return {symbol: {"symbol": symbol, "latest": 10.0} for symbol in symbols}


def test_quote_cache_prioritizes_focus_and_rotates_background() -> None:
    provider = RecordingProvider()
    focus_symbols = [f"{index:06d}.SZ" for index in range(100)]
    other_symbols = [f"6{index:05d}.SH" for index in range(100)]
    cache = SectorQuoteCache(
        provider,  # type: ignore[arg-type]
        lambda: {"FOCUS": focus_symbols, "OTHER": other_symbols},
        focus_seconds=3,
        background_seconds=10,
        batch_size=80,
        market_session=lambda: True,
    )
    cache.focus("FOCUS")

    assert cache.poll_once(now=1.0) is True
    assert provider.calls[0] == focus_symbols[:80]
    assert cache.poll_once(now=1.25) is True
    assert provider.calls[1] == other_symbols[:80]
    assert cache.poll_once(now=2.5) is True
    assert provider.calls[2] == focus_symbols[80:]
    assert len(cache.quotes()) == 180


def test_quote_cache_uses_exponential_backoff(monkeypatch) -> None:
    provider = RecordingProvider(fail=True)
    cache = SectorQuoteCache(
        provider,  # type: ignore[arg-type]
        lambda: {"FOCUS": ["000001.SZ"]},
        market_session=lambda: True,
    )
    monkeypatch.setattr("app.services.sector_quote_cache.random.uniform", lambda *_args: 0.0)
    cache.focus("FOCUS")

    assert cache.poll_once(now=1.0) is False
    assert cache.status()["failure_count"] == 1
    assert cache.poll_once(now=5.9) is False
    assert len(provider.calls) == 1
    assert cache.poll_once(now=6.0) is False
    assert len(provider.calls) == 2


def test_quote_cache_focuses_held_symbols_without_a_board() -> None:
    provider = RecordingProvider()
    cache = SectorQuoteCache(
        provider,  # type: ignore[arg-type]
        lambda: {"OTHER": ["600000.SH"]},
        market_session=lambda: True,
    )
    cache.focus_symbols(["000001.SZ"])

    assert cache.poll_once(now=1.0) is True
    assert provider.calls == [["000001.SZ"]]
