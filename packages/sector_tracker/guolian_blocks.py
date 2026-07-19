from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import base64
import plistlib
import re


SECTOR_NAME_ALIASES = {
    "影视动漫制作": "数字媒体",
}
BANK_INDUSTRY_NAMES = {"农商行", "城商行", "股份制银行", "国有大型银行"}


@dataclass(frozen=True)
class GuolianBlockConfig:
    root: Path
    watchlist_root: Path | None = None


class GuolianBlockProvider:
    def __init__(self, config: GuolianBlockConfig) -> None:
        self.config = config

    def get_constituents(self, sector_name: str, kind: str) -> list[dict[str, object]]:
        if kind == "watchlist":
            block = next((row for row in self.get_watchlist_blocks() if row["name"] == sector_name), None)
            return list(block.get("members") or []) if block else []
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

    def get_watchlist_blocks(self) -> list[dict[str, object]]:
        public_dir = self._watchlist_public_dir()
        rows: list[dict[str, object]] = []
        if public_dir is not None:
            index_files = sorted(public_dir.glob("blockstock_*__public__CAA=.dat"))
            if index_files:
                index_file = index_files[0]
                prefix = index_file.name.removesuffix("CAA=.dat")
                for group_id in _read_watchlist_index(index_file):
                    key = base64.b64encode(_raw_group_id(group_id)).decode()
                    group_file = public_dir / f"{prefix}{key}.dat"
                    if not group_file.exists():
                        continue
                    name, stocks = _parse_watchlist_group(group_file)
                    if not name:
                        continue
                    members = [
                        {
                            "symbol": _format_symbol(code, market),
                            "code": code,
                            "name": code,
                            "market": market,
                            "source": "guolian_watchlist",
                            "block_name": name,
                        }
                        for code, market in stocks
                        if _format_symbol(code, market)
                    ]
                    rows.append(
                        {
                            "code": f"GLZQ{group_id.upper()}",
                            "name": name,
                            "kind": "watchlist",
                            "change_pct": None,
                            "source": "guolian_watchlist",
                            "member_count": len(members),
                            "members": members,
                        }
                    )
        bank_members = self._bank_members()
        if bank_members and not any(row["name"] == "银行" for row in rows):
            rows.append(
                {
                    "code": "GLBANK",
                    "name": "银行",
                    "kind": "watchlist",
                    "change_pct": None,
                    "source": "guolian_industry_bundle",
                    "member_count": len(bank_members),
                    "members": bank_members,
                }
            )
        return rows

    def _bank_members(self) -> list[dict[str, object]]:
        output: dict[str, dict[str, object]] = {}
        for path in self._paths("industry"):
            if not path.exists():
                continue
            names, members = _parse_block_file(path, path.stat().st_mtime_ns)
            for block_id, name in names.items():
                if name not in BANK_INDUSTRY_NAMES:
                    continue
                for market, code in members.get(block_id, []):
                    symbol = _format_symbol(code, market)
                    if not symbol:
                        continue
                    output[symbol] = {
                        "symbol": symbol,
                        "code": code,
                        "name": code,
                        "market": market,
                        "source": "guolian_industry_bundle",
                        "block_name": name,
                    }
        return list(output.values())

    def _watchlist_public_dir(self) -> Path | None:
        candidates = [self.config.watchlist_root, self.config.root.parent / "cloud_store"]
        for candidate in candidates:
            if candidate is None or not candidate.exists():
                continue
            if candidate.name == "public" and list(candidate.glob("blockstock_*__public__CAA=.dat")):
                return candidate
            matches = sorted(candidate.glob("blockstock_*/public"))
            if matches:
                return matches[0]
        return None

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


def _read_watchlist_index(path: Path) -> list[str]:
    payload = _keyed_archive_data(path)
    if not payload or payload[0] != 0x0A:
        return []
    length, position = _read_varint(payload, 1)
    return [item for item in payload[position : position + length].decode("ascii", "ignore").split(",") if item]


def _parse_watchlist_group(path: Path) -> tuple[str, list[tuple[str, str]]]:
    payload = _keyed_archive_data(path)
    position = 0
    name = ""
    stocks: list[tuple[str, str]] = []
    while position < len(payload):
        tag = payload[position]
        position += 1
        length, position = _read_varint(payload, position)
        value = payload[position : position + length]
        position += length
        if tag == 0x0A:
            padded = value + b"=" * ((4 - len(value) % 4) % 4)
            try:
                name = base64.b64decode(padded).decode("gbk")
            except Exception:
                name = value.decode("utf-8", "ignore")
        elif tag == 0x1A:
            code_text, _, market_text = value.decode("utf-8", "ignore").partition(",")
            codes = [item for item in code_text.strip("|").split("|") if item]
            markets = [item for item in market_text.strip("|").split("|") if item]
            stocks = list(zip(codes, markets))
    return name, stocks


def _keyed_archive_data(path: Path) -> bytes:
    try:
        archive = plistlib.loads(path.read_bytes())
        value = archive["$objects"][3]["NS.data"]
        return bytes(value)
    except (KeyError, IndexError, TypeError, ValueError, plistlib.InvalidFileException):
        return b""


def _raw_group_id(group_id: str) -> bytes:
    value = int(group_id, 16)
    parts: list[int] = []
    while True:
        byte = value & 0x7F
        value >>= 7
        parts.append(byte | 0x80 if value else byte)
        if not value:
            return bytes([0x08, *parts])


def _read_varint(data: bytes, position: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while position < len(data):
        byte = data[position]
        position += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, position
        shift += 7
    return 0, len(data)
