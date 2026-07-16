from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re


SECTOR_NAME_ALIASES = {
    "影视动漫制作": "数字媒体",
}


@dataclass(frozen=True)
class GuolianBlockConfig:
    root: Path


class GuolianBlockProvider:
    def __init__(self, config: GuolianBlockConfig) -> None:
        self.config = config

    def get_constituents(self, sector_name: str, kind: str) -> list[dict[str, object]]:
        candidates: list[tuple[str, list[tuple[str, str]]]] = []
        for path in self._paths(kind):
            if not path.exists():
                continue
            names, members = _parse_block_file(path, path.stat().st_mtime_ns)
            for block_id, name in names.items():
                if members.get(block_id):
                    candidates.append((name, members[block_id]))
        matched = _best_name_match(sector_name, [row[0] for row in candidates])
        if matched is None:
            return []
        stocks = next(stocks for name, stocks in candidates if name == matched)
        return [
            {
                "symbol": _format_symbol(code, market),
                "code": code,
                "name": code,
                "market": market,
                "source": "guolian",
                "block_name": matched,
            }
            for market, code in stocks
            if _format_symbol(code, market)
        ]

    def _paths(self, kind: str) -> list[Path]:
        if kind == "concept":
            return [self.config.root / "block_conception.ini"]
        if kind == "industry":
            return [self.config.root / "block_industry.ini", self.config.root / "block_industry3.ini"]
        return [
            self.config.root / "block_industry.ini",
            self.config.root / "block_industry3.ini",
            self.config.root / "block_conception.ini",
        ]


@lru_cache(maxsize=12)
def _parse_block_file(path: Path, mtime_ns: int) -> tuple[dict[str, str], dict[str, list[tuple[str, str]]]]:
    del mtime_ns
    text = path.read_text(encoding="gbk", errors="ignore")
    names: dict[str, str] = {}
    members: dict[str, list[tuple[str, str]]] = {}
    section = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        key, separator, value = line.partition("=")
        if not separator:
            continue
        if section == "BLOCK_NAME_MAP_TABLE" and value:
            names[key] = value
        elif section == "BLOCK_STOCK_CONTEXT" and value:
            members[key] = [
                (market, code)
                for item in value.split(",")
                if ":" in item
                for market, code in [item.split(":", maxsplit=1)]
                if code
            ]
    return names, members


def _best_name_match(target: str, names: list[str]) -> str | None:
    normalized_target = _normalize_name(SECTOR_NAME_ALIASES.get(target, target))
    exact = [name for name in names if _normalize_name(name) == normalized_target]
    if exact:
        return min(exact, key=len)
    partial = [
        name
        for name in names
        if normalized_target in _normalize_name(name) or _normalize_name(name) in normalized_target
    ]
    return min(partial, key=lambda name: (abs(len(_normalize_name(name)) - len(normalized_target)), len(name))) if partial else None


def _normalize_name(value: str) -> str:
    normalized = re.sub(r"[\s/·\-]", "", value)
    normalized = re.sub(r"[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+$", "", normalized)
    normalized = re.sub(r"[一二三四五六七八九十]+级$", "", normalized)
    return normalized.replace("板块", "")


def _format_symbol(code: str, market: str) -> str:
    if market in {"17", "22"}:
        return f"{code}.SH"
    if market == "33":
        return f"{code}.SZ"
    if market == "-105":
        return f"{code}.BJ"
    return ""
