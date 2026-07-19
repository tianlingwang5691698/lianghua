from __future__ import annotations

import json
import urllib.request
from urllib.parse import urlencode
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BotSendResult:
    configured: bool
    ok: bool
    provider: str
    status: str
    message: str


def send_markdown_to_bot(
    *,
    title: str,
    markdown: str,
    webhook_url: str,
    provider: str = "generic",
    timeout: float = 3.0,
) -> BotSendResult:
    if not webhook_url:
        return BotSendResult(
            configured=False,
            ok=False,
            provider=provider,
            status="not_configured",
            message="REPORT_BOT_WEBHOOK_URL is empty",
        )
    normalized = provider.lower().strip()
    payload = _payload(provider, title, markdown)
    is_serverchan = normalized in {"serverchan", "server_chan", "server酱"}
    request = urllib.request.Request(
        webhook_url,
        data=(
            urlencode({"title": title, "desp": markdown}).encode("utf-8")
            if is_serverchan
            else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ),
        headers={"Content-Type": "application/x-www-form-urlencoded" if is_serverchan else "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="ignore")[:300]
            return BotSendResult(
                configured=True,
                ok=200 <= int(response.status) < 300,
                provider=provider,
                status=str(response.status),
                message=body,
            )
    except Exception as exc:  # pragma: no cover - exact network errors vary by platform.
        return BotSendResult(
            configured=True,
            ok=False,
            provider=provider,
            status="send_failed",
            message=str(exc),
        )


def _payload(provider: str, title: str, markdown: str) -> dict[str, Any]:
    normalized = provider.lower().strip()
    if normalized in {"wecom", "wechat_work", "企业微信"}:
        return {"msgtype": "markdown", "markdown": {"content": markdown}}
    if normalized in {"dingtalk", "ding", "钉钉"}:
        return {"msgtype": "markdown", "markdown": {"title": title, "text": markdown}}
    if normalized in {"feishu", "lark", "飞书"}:
        return {"msg_type": "interactive", "card": {"header": {"title": {"tag": "plain_text", "content": title}}, "elements": [{"tag": "markdown", "content": markdown}]}}
    if normalized == "bark":
        return {"title": title, "body": markdown}
    return {"title": title, "text": markdown, "markdown": markdown}
