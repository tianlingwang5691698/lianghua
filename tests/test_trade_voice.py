from app.services.trade_voice import build_trade_voice_text


def test_trade_voice_text_covers_all_alert_types() -> None:
    common = {"board_name": "光模块", "stock_name": "中际旭创"}

    buy_near = build_trade_voice_text(
        kind="buy_near", period="5m", distance_pct=-0.72, **common
    )
    buy = build_trade_voice_text(
        kind="buy", price=128.36, event_time="2026-07-21 10:15:08", **common
    )
    sell_near = build_trade_voice_text(
        kind="sell_near", period="5m", ma_window=77, distance_pct=0.48, **common
    )
    sell = build_trade_voice_text(
        kind="sell", price=126.18, event_time="2026-07-21 14:35:02", **common
    )

    assert buy_near == "接近买点预警。光模块板块。龙头股，中际旭创。5分钟，距离买入条件还有百分之0.72。"
    assert buy == "光模块板块。中际旭创，开始买入。价格，128.36元。时间，10点15分。"
    assert sell_near == "接近卖点预警。光模块板块。持仓股，中际旭创。5分钟，距离跌破MA77还有百分之0.48。"
    assert sell == "光模块板块。中际旭创，开始卖出。价格，126.18元。时间，14点35分。"
