from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class IpoReportInput:
    name: str
    code: str
    sector: str
    market: str
    subscription_date: str
    payment_date: str
    issue_price: float
    issue_pe: float
    industry_pe: float
    lot_shares: int
    available_quota: int
    cash_available: float | None = None
    theme_matched: bool = False
    revenue_growth: float | None = None
    profit_growth: float | None = None
    gross_margin: float | None = None
    operating_cashflow_positive: bool | None = None
    has_import_substitution: bool | None = None
    has_high_growth_applications: bool | None = None
    customer_concentration_risk: bool | None = None
    tech_barrier: str | None = None
    market_sentiment_score: float | None = None


def build_ipo_report(item: IpoReportInput) -> dict[str, Any]:
    pe_gap = round(item.industry_pe - item.issue_pe, 2)
    one_lot_payment = round(item.issue_price * item.lot_shares, 2)
    scores = {
        "valuation": _valuation_score(item.issue_pe, item.industry_pe),
        "growth": _growth_score(item),
        "profit_quality": _profit_quality_score(item),
        "competitiveness": _competitiveness_score(item),
        "break_risk": _break_risk_score(item, pe_gap),
        "funding": _funding_score(item, one_lot_payment),
    }
    total_score = round(
        scores["valuation"] * 0.24
        + scores["growth"] * 0.20
        + scores["profit_quality"] * 0.16
        + scores["competitiveness"] * 0.16
        + scores["break_risk"] * 0.14
        + scores["funding"] * 0.10,
        1,
    )
    return {
        "name": item.name,
        "code": item.code,
        "conclusion": _conclusion(total_score),
        "total_score": total_score,
        "pe_gap": pe_gap,
        "one_lot_payment": one_lot_payment,
        "scores": scores,
        "summary": _summary(item, total_score, pe_gap),
        "dimensions": _dimensions(item, scores, pe_gap, one_lot_payment),
        "risks": _risks(item),
        "markdown": render_ipo_report_markdown(item, total_score, pe_gap, one_lot_payment, scores),
        "research_only": True,
    }


def render_ipo_report_markdown(
    item: IpoReportInput,
    total_score: float,
    pe_gap: float,
    one_lot_payment: float,
    scores: dict[str, float],
) -> str:
    dimensions = _dimensions(item, scores, pe_gap, one_lot_payment)
    risks = _risks(item)
    rows = [
        f"【新股申购报告】{item.name} {item.code}",
        "",
        f"结论：{_conclusion(total_score)}",
        f"综合评分：{total_score}/100",
        f"核心逻辑：{_summary(item, total_score, pe_gap)}",
        "",
        "1. 基本信息",
        f"- 方向：{item.sector}",
        f"- 市场：{item.market}",
        f"- 申购日：{item.subscription_date}",
        f"- 缴款日：{item.payment_date}",
        f"- 发行价：{item.issue_price:.2f}",
        f"- 单签缴款：{one_lot_payment:,.2f}元",
        f"- 当前可申购额度：{item.available_quota}股",
        "",
        "2. 六维分析",
    ]
    labels = {
        "valuation": "估值",
        "growth": "成长潜力",
        "profit_quality": "盈利质量",
        "competitiveness": "竞争力",
        "break_risk": "破发风险",
        "funding": "资金",
    }
    for key, label in labels.items():
        rows.append(f"- {label}：{scores[key]:.1f}/100，{dimensions[key]}")
    rows.extend([
        "",
        "3. 主要风险",
        *[f"- {risk}" for risk in risks],
        "",
        "4. 操作",
        "- 申购前以券商 App 显示的新股额度、发行价、申购上限为准。",
    ])
    return "\n".join(rows)


def _valuation_score(issue_pe: float, industry_pe: float) -> float:
    if issue_pe <= 0 or industry_pe <= 0:
        return 50
    discount = industry_pe / issue_pe - 1
    return _bounded(55 + discount * 80)


def _growth_score(item: IpoReportInput) -> float:
    score = 50 + (15 if item.theme_matched else 0)
    if item.revenue_growth is not None:
        score += _growth_points(item.revenue_growth)
    if item.profit_growth is not None:
        score += _growth_points(item.profit_growth)
    if item.has_import_substitution:
        score += 8
    if item.has_high_growth_applications:
        score += 8
    return _bounded(score)


def _profit_quality_score(item: IpoReportInput) -> float:
    score = 50
    if item.gross_margin is not None:
        score += 18 if item.gross_margin >= 0.35 else 10 if item.gross_margin >= 0.25 else -8
    if item.profit_growth is not None:
        score += _growth_points(item.profit_growth)
    if item.operating_cashflow_positive is True:
        score += 14
    if item.operating_cashflow_positive is False:
        score -= 14
    return _bounded(score)


def _competitiveness_score(item: IpoReportInput) -> float:
    score = 52 + (10 if item.theme_matched else 0)
    if item.tech_barrier:
        score += 10
    if item.has_import_substitution:
        score += 8
    if item.customer_concentration_risk is True:
        score -= 14
    return _bounded(score)


def _break_risk_score(item: IpoReportInput, pe_gap: float) -> float:
    score = 56 + min(max(pe_gap, -20), 20) * 1.5
    if item.issue_price >= 80:
        score -= 12
    elif item.issue_price >= 50:
        score -= 6
    if item.market_sentiment_score is not None:
        score += (item.market_sentiment_score - 50) * 0.35
    return _bounded(score)


def _funding_score(item: IpoReportInput, one_lot_payment: float) -> float:
    if item.cash_available is None:
        return 72 if item.available_quota >= item.lot_shares else 45
    score = 80 if item.cash_available >= one_lot_payment else 35
    if item.available_quota < item.lot_shares:
        score -= 30
    return _bounded(score)


def _growth_points(value: float) -> float:
    if value >= 0.5:
        return 18
    if value >= 0.25:
        return 12
    if value >= 0.1:
        return 6
    if value >= 0:
        return 0
    return -10


def _conclusion(score: float) -> str:
    if score >= 78:
        return "建议顶格申购"
    if score >= 65:
        return "建议申购"
    if score >= 52:
        return "谨慎申购"
    return "放弃申购"


def _summary(item: IpoReportInput, total_score: float, pe_gap: float) -> str:
    parts = []
    parts.append("发行估值低于行业" if pe_gap > 0 else "发行估值不低于行业")
    if item.theme_matched:
        parts.append(f"{item.sector}主题匹配")
    if item.cash_available is not None:
        parts.append("资金覆盖单签缴款" if item.cash_available >= item.issue_price * item.lot_shares else "资金未覆盖单签缴款")
    if total_score < 65:
        parts.append("需补充成长和盈利质量数据")
    return " + ".join(parts)


def _dimensions(item: IpoReportInput, scores: dict[str, float], pe_gap: float, one_lot_payment: float) -> dict[str, str]:
    return {
        "valuation": f"发行PE {item.issue_pe:.2f}，行业PE {item.industry_pe:.2f}，估值差 {pe_gap:.2f}",
        "growth": _growth_text(item),
        "profit_quality": _profit_text(item),
        "competitiveness": _competition_text(item),
        "break_risk": f"发行价 {item.issue_price:.2f}，估值差 {pe_gap:.2f}，破发安全分 {scores['break_risk']:.1f}",
        "funding": f"单签缴款 {one_lot_payment:,.2f}元，额度 {item.available_quota}股",
    }


def _growth_text(item: IpoReportInput) -> str:
    rows = [f"{item.sector}主题{'命中' if item.theme_matched else '未命中'}"]
    if item.revenue_growth is not None:
        rows.append(f"营收增速 {item.revenue_growth:.1%}")
    if item.profit_growth is not None:
        rows.append(f"利润增速 {item.profit_growth:.1%}")
    if item.has_import_substitution is not None:
        rows.append(f"国产替代{'是' if item.has_import_substitution else '未确认'}")
    if item.has_high_growth_applications is not None:
        rows.append(f"高景气应用{'是' if item.has_high_growth_applications else '未确认'}")
    return "，".join(rows)


def _profit_text(item: IpoReportInput) -> str:
    rows = []
    if item.gross_margin is not None:
        rows.append(f"毛利率 {item.gross_margin:.1%}")
    if item.operating_cashflow_positive is not None:
        rows.append(f"经营现金流{'为正' if item.operating_cashflow_positive else '偏弱'}")
    if item.profit_growth is not None:
        rows.append(f"利润增速 {item.profit_growth:.1%}")
    return "，".join(rows) if rows else "缺少毛利率、现金流、利润增速，需要补充招股书数据"


def _competition_text(item: IpoReportInput) -> str:
    rows = []
    if item.tech_barrier:
        rows.append(f"技术壁垒：{item.tech_barrier}")
    if item.customer_concentration_risk is not None:
        rows.append(f"客户集中度风险{'存在' if item.customer_concentration_risk else '未见明显风险'}")
    if item.has_import_substitution:
        rows.append("具备国产替代叙事")
    return "，".join(rows) if rows else "缺少核心产品、客户结构、行业地位，需要补充招股书数据"


def _risks(item: IpoReportInput) -> list[str]:
    risks = []
    if item.issue_price >= 50:
        risks.append("发行价绝对值较高，中签缴款和上市波动压力更大")
    if item.customer_concentration_risk is not False:
        risks.append("客户集中度、核心客户稳定性需要确认")
    if item.revenue_growth is None or item.profit_growth is None:
        risks.append("成长性数据缺失，需补充近三年营收和净利润增速")
    if item.operating_cashflow_positive is None:
        risks.append("现金流质量未确认")
    return risks or ["暂无重大风险，但仍需以招股书和券商 App 信息为准"]


def _bounded(value: float) -> float:
    return round(min(100, max(0, value)), 1)
