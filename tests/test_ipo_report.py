from packages.research.ipo_report import IpoReportInput, build_ipo_report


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
