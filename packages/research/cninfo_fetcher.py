from __future__ import annotations

from datetime import date, timedelta
import json
from typing import Any
from urllib import parse, request

from packages.research.event_store import ResearchEvent


CNINFO_QUERY_URL = "https://www.cninfo.com.cn/new/hisAnnouncement/query"
CNINFO_ORG_IDS = {
    "000001.SZ": "gssz0000001",
    "000625.SZ": "gssz0000625",
    "000858.SZ": "gssz0000858",
    "002050.SZ": "gssz002050",
    "002179.SZ": "gssz002179",
    "002230.SZ": "gssz002230",
    "002371.SZ": "gssz002371",
    "002594.SZ": "gssz002594",
    "300750.SZ": "9900024102",
    "600519.SH": "gssh0600519",
    "600760.SH": "gssh0600760",
    "601127.SH": "9900029864",
    "601318.SH": "gssh0601318",
    "688256.SH": "9900034955",
}


def fetch_cninfo_announcements(symbol: str, *, timeout: float, days: int = 30, page_size: int = 20) -> list[ResearchEvent]:
    today = date.today()
    start = today - timedelta(days=days)
    payload = {
        "pageNum": "1",
        "pageSize": str(min(max(page_size, 1), 30)),
        "column": _column(symbol),
        "tabName": "fulltext",
        "plate": "",
        "stock": _stock_param(symbol),
        "searchkey": "",
        "secid": "",
        "category": "",
        "trade": "",
        "seDate": f"{start.isoformat()}~{today.isoformat()}",
        "sortName": "time",
        "sortType": "desc",
        "isHLtitle": "true",
    }
    body = parse.urlencode(payload).encode("utf-8")
    req = request.Request(
        CNINFO_QUERY_URL,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Origin": "https://www.cninfo.com.cn",
            "Referer": "https://www.cninfo.com.cn/new/commonUrl/pageOfSearch?url=disclosure/list/search",
            "User-Agent": "Mozilla/5.0 research-cache-fetcher",
            "X-Requested-With": "XMLHttpRequest",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    announcements = data.get("announcements") if isinstance(data, dict) else []
    if not isinstance(announcements, list):
        return []
    return [_to_event(symbol, row) for row in announcements if isinstance(row, dict)]


def _to_event(symbol: str, row: dict[str, Any]) -> ResearchEvent:
    title = _clean_title(str(row.get("announcementTitle", row.get("title", "公告"))))
    published_at = _published_date(row.get("announcementTime", row.get("announcementDate")))
    return ResearchEvent(
        symbol=symbol.upper(),
        type="notice",
        source="cninfo",
        title=title,
        summary=title,
        published_at=published_at,
        sentiment=_sentiment(title),
        impact=_impact(title),
    )


def _column(symbol: str) -> str:
    return "sse" if symbol.upper().endswith(".SH") else "szse"


def _stock_param(symbol: str) -> str:
    normalized = symbol.upper()
    code = normalized.split(".")[0]
    org_id = CNINFO_ORG_IDS.get(normalized)
    return f"{code},{org_id}" if org_id else code


def _published_date(value: object) -> str:
    if isinstance(value, int | float):
        return date.fromtimestamp(float(value) / 1000).isoformat()
    text = str(value or "")[:10]
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        return date.today().isoformat()


def _clean_title(value: str) -> str:
    return value.replace("<em>", "").replace("</em>", "").strip()


def _sentiment(title: str) -> float:
    negative = ("减持", "处罚", "亏损", "风险", "终止", "诉讼", "问询", "立案")
    positive = ("增长", "中标", "回购", "增持", "预增", "利润分配", "重大合同")
    if any(word in title for word in negative):
        return -0.35
    if any(word in title for word in positive):
        return 0.25
    return 0.0


def _impact(title: str) -> float:
    important = ("年度报告", "季度报告", "业绩", "重大", "回购", "减持", "处罚", "问询")
    return 0.75 if any(word in title for word in important) else 0.45
