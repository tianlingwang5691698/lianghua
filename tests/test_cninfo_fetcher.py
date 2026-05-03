import json
from urllib.error import URLError

from packages.research.cninfo_fetcher import fetch_cninfo_announcements


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload, ensure_ascii=False).encode("utf-8")


def test_fetch_cninfo_announcements_maps_rows(monkeypatch) -> None:
    def fake_urlopen(_request, timeout: float):
        assert timeout == 3
        return FakeResponse({
            "announcements": [
                {"announcementTitle": "<em>宁德时代</em>：年度报告", "announcementTime": 1777564800000},
                {"announcementTitle": "关于回购股份的公告", "announcementTime": 1777478400000},
            ]
        })

    monkeypatch.setattr("packages.research.cninfo_fetcher.request.urlopen", fake_urlopen)

    rows = fetch_cninfo_announcements("300750.SZ", timeout=3)

    assert len(rows) == 2
    assert rows[0].symbol == "300750.SZ"
    assert rows[0].type == "notice"
    assert rows[0].source == "cninfo"
    assert "<em>" not in rows[0].title
    assert rows[0].impact > 0.5


def test_fetch_cninfo_announcements_raises_network_errors(monkeypatch) -> None:
    def fake_urlopen(_request, timeout: float):
        raise URLError("blocked")

    monkeypatch.setattr("packages.research.cninfo_fetcher.request.urlopen", fake_urlopen)

    try:
        fetch_cninfo_announcements("300750.SZ", timeout=3)
    except URLError as exc:
        assert "blocked" in str(exc)
    else:
        raise AssertionError("expected URLError")
