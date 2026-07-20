from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from threading import Lock

from app.core.config import settings


_synthesis_lock = Lock()


def build_trade_voice_text(
    *,
    kind: str,
    board_name: str,
    stock_name: str,
    price: float | None = None,
    event_time: str = "",
    period: str = "",
    ma_window: int | None = None,
    distance_pct: float | None = None,
) -> str:
    board = board_name.strip() or "未知"
    stock = stock_name.strip() or "未知"
    if kind == "buy_near":
        return (
            f"接近买点预警。{board}板块。龙头股，{stock}。"
            f"{_period_label(period)}，距离买入条件还有百分之{_distance(distance_pct)}。"
        )
    if kind == "sell_near":
        return (
            f"接近卖点预警。{board}板块。持仓股，{stock}。"
            f"{_period_label(period)}，距离跌破{_ma_label(ma_window)}还有百分之{_distance(distance_pct)}。"
        )
    if kind in {"buy", "sell"}:
        action = "买入" if kind == "buy" else "卖出"
        return (
            f"{board}板块。{stock}，开始{action}。"
            f"价格，{_price(price)}元。时间，{_time_label(event_time)}。"
        )
    raise ValueError("unsupported voice alert kind")


def synthesize_trade_voice(text: str) -> bytes:
    command = Path(settings.trade_voice_tts_command).expanduser()
    if not settings.trade_voice_enabled or not command.is_file():
        raise RuntimeError("trade voice engine is unavailable")
    with _synthesis_lock, tempfile.TemporaryDirectory(prefix="trade-voice-") as temp_dir:
        output_dir = Path(temp_dir)
        output_file = output_dir / "alert.wav"
        result = subprocess.run(
            [
                str(command),
                "--model", settings.trade_voice_model,
                "--text", text,
                "--voice", settings.trade_voice_voice,
                "--lang_code", "z",
                "--speed", str(settings.trade_voice_speed),
                "--output_path", str(output_dir),
                "--file_prefix", "alert",
                "--audio_format", "wav",
                "--join_audio",
            ],
            check=False,
            capture_output=True,
            timeout=settings.trade_voice_timeout_seconds,
        )
        if result.returncode != 0 or not output_file.is_file():
            error = result.stderr.decode("utf-8", "ignore")[-240:]
            raise RuntimeError(f"trade voice generation failed: {error}")
        return output_file.read_bytes()


def _distance(value: float | None) -> str:
    return f"{abs(float(value or 0)):.2f}"


def _price(value: float | None) -> str:
    return f"{float(value or 0):.2f}"


def _period_label(value: str) -> str:
    if value == "week":
        return "周线"
    if value == "day":
        return "日线"
    return value.replace("m", "分钟") if value else "当前周期"


def _ma_label(value: int | None) -> str:
    return f"MA{value}" if value else "均线"


def _time_label(value: str) -> str:
    digits = "".join(character for character in value if character.isdigit())
    if len(digits) >= 12:
        return f"{int(digits[8:10])}点{digits[10:12]}分"
    return value or "当前"
