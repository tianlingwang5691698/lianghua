from packages.research.ipo_report import IpoReportInput, build_ipo_report
from packages.research.notification import send_markdown_to_bot
from urllib.parse import parse_qs


def _ipo_payload() -> dict[str, object]:
    return {
        "name": "惠康科技",
        "code": "001237",
        "sector": "半导体",
        "market": "SZ",
        "subscription_date": "2026-05-13",
        "payment_date": "2026-05-15",
        "issue_price": 53.26,
        "issue_pe": 21.04,
        "industry_pe": 29.88,
        "lot_shares": 500,
        "available_quota": 10000,
        "cash_available": 30000,
        "theme_matched": True,
        "has_import_substitution": True,
        "has_high_growth_applications": True,
    }


def test_ipo_report_explains_pe_gap_and_dimensions() -> None:
    report = build_ipo_report(
        IpoReportInput(
            name="惠康科技",
            code="001237",
            sector="半导体",
            market="SZ",
            subscription_date="2026-05-13",
            payment_date="2026-05-15",
            issue_price=53.26,
            issue_pe=21.04,
            industry_pe=29.88,
            lot_shares=500,
            available_quota=10000,
            cash_available=30000,
            theme_matched=True,
            has_import_substitution=True,
            has_high_growth_applications=True,
        )
    )

    assert report["pe_gap"] == 8.84
    assert report["one_lot_payment"] == 26630.0
    assert report["research_only"] is True
    assert "估值" in report["markdown"]
    assert "成长潜力" in report["markdown"]
    assert "盈利质量" in report["markdown"]
    assert "竞争力" in report["markdown"]
    assert "破发风险" in report["markdown"]
    assert "资金" in report["markdown"]
    assert "发行PE 21.04，行业PE 29.88，估值差 8.84" in report["markdown"]


def test_ipo_report_flags_missing_quality_data() -> None:
    report = build_ipo_report(
        IpoReportInput(
            name="样例股份",
            code="001000",
            sector="制造",
            market="SZ",
            subscription_date="2026-05-13",
            payment_date="2026-05-15",
            issue_price=20,
            issue_pe=35,
            industry_pe=25,
            lot_shares=500,
            available_quota=500,
        )
    )

    assert report["pe_gap"] == -10
    assert any("成长性数据缺失" in risk for risk in report["risks"])
    assert "缺少毛利率、现金流、利润增速" in report["markdown"]


def test_bot_sender_is_safe_when_webhook_not_configured() -> None:
    result = send_markdown_to_bot(title="t", markdown="m", webhook_url="")

    assert result.configured is False
    assert result.ok is False
    assert result.status == "not_configured"


def test_bot_sender_uses_serverchan_form_payload(monkeypatch) -> None:
    captured = {}

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self):
            return b'{"code":0,"message":"SUCCESS"}'

    def fake_urlopen(request, timeout: float):
        captured["content_type"] = request.headers["Content-type"]
        captured["payload"] = parse_qs(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr("packages.research.notification.urllib.request.urlopen", fake_urlopen)
    result = send_markdown_to_bot(
        title="交易提醒",
        markdown="已成交",
        webhook_url="https://sctapi.ftqq.com/example.send",
        provider="serverchan",
        timeout=2.0,
    )

    assert result.ok is True
    assert captured["content_type"] == "application/x-www-form-urlencoded"
    assert captured["payload"] == {"title": ["交易提醒"], "desp": ["已成交"]}
    assert captured["timeout"] == 2.0


def test_ipo_report_api_returns_full_markdown_without_bot_config() -> None:
    from fastapi.testclient import TestClient

    from apps.api.app.main import app

    response = TestClient(app).post("/research/ipo/report", json=_ipo_payload())

    assert response.status_code == 200
    payload = response.json()
    assert payload["research_only"] is True
    assert payload["bot_ready"] is False
    assert "【新股申购报告】惠康科技 001237" in payload["markdown"]
    assert "六维分析" in payload["markdown"]


def test_ipo_send_api_returns_not_configured_without_webhook() -> None:
    from fastapi.testclient import TestClient

    from apps.api.app.core.config import settings
    from apps.api.app.main import app

    original_url = settings.report_bot_webhook_url
    settings.report_bot_webhook_url = ""
    try:
        response = TestClient(app).post("/research/ipo/send", json=_ipo_payload())
    finally:
        settings.report_bot_webhook_url = original_url

    assert response.status_code == 200
    payload = response.json()
    assert payload["research_only"] is True
    assert payload["bot"]["status"] == "not_configured"
    assert "【新股申购报告】惠康科技 001237" in payload["report"]["markdown"]
