from packages.research.eastmoney_news_fetcher import fetch_eastmoney_news


class FakeFrame:
    def __init__(self, rows: list[dict[str, object]]) -> None:
        self.rows = rows

    def head(self, _limit: int) -> "FakeFrame":
        return self

    def to_dict(self, orient: str) -> list[dict[str, object]]:
        assert orient == "records"
        return self.rows


def test_fetch_eastmoney_news_maps_rows(monkeypatch) -> None:
    def fake_stock_news_em(symbol: str) -> FakeFrame:
        assert symbol == "300750"
        return FakeFrame([
            {
                "新闻标题": "宁德时代订单增长",
                "新闻内容": "公司海外合作订单增长。",
                "发布时间": "2026-05-03 09:30:00",
                "文章来源": "东方财富",
            }
        ])

    monkeypatch.setattr("akshare.stock_news_em", fake_stock_news_em)

    rows = fetch_eastmoney_news("300750.SZ", timeout=3)

    assert len(rows) == 1
    assert rows[0].symbol == "300750.SZ"
    assert rows[0].type == "news"
    assert rows[0].source == "eastmoney"
    assert rows[0].published_at == "2026-05-03"
    assert rows[0].sentiment > 0
