from __future__ import annotations

from app.api.data import DEFAULT_A_SHARE_SYMBOLS, MARKET_MONITOR_GROUPS

RESEARCH_SYMBOLS_BY_THEME: dict[str, list[str]] = {
    "ai": [
        "688256.SH", "601138.SH", "603019.SH", "000977.SZ", "002230.SZ", "688111.SH", "002371.SZ", "300223.SZ",
        "300308.SZ", "300502.SZ", "300474.SZ", "300496.SZ", "603986.SH", "688041.SH", "688981.SH", "688008.SH",
    ],
    "robotics": [
        "300124.SZ", "688017.SH", "002747.SZ", "002896.SZ", "300607.SZ", "688169.SH", "688322.SH",
        "002031.SZ", "002008.SZ", "002559.SZ", "603728.SH", "688160.SH", "688017.SH", "300024.SZ",
    ],
    "defense": [
        "600760.SH", "000768.SZ", "600893.SH", "002179.SZ", "600150.SH", "600316.SH", "600372.SH", "600765.SH",
        "002025.SZ", "300395.SZ", "300474.SZ", "688297.SH",
    ],
    "ev": [
        "002594.SZ", "300750.SZ", "601127.SH", "000625.SZ", "601633.SH", "300014.SZ", "300274.SZ", "601689.SH",
        "002050.SZ", "603305.SH", "600699.SH", "002460.SZ", "002466.SZ", "603799.SH", "300073.SZ", "002812.SZ",
    ],
}


def research_symbols(themes: list[str] | None = None) -> list[str]:
    requested = set(themes or RESEARCH_SYMBOLS_BY_THEME.keys())
    symbols: list[str] = list(DEFAULT_A_SHARE_SYMBOLS)
    for group in MARKET_MONITOR_GROUPS:
        symbols.extend(str(symbol) for symbol in group["symbols"])
    for theme, rows in RESEARCH_SYMBOLS_BY_THEME.items():
        if theme in requested:
            symbols.extend(rows)
    return sorted(dict.fromkeys(symbol.upper() for symbol in symbols))
