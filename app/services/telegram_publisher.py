from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import httpx

from app.config import Settings


@dataclass
class TelegramResult:
    ok: bool
    message_id: Optional[str] = None
    error: Optional[str] = None
    skipped: bool = False


class TelegramPublisher:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base = f"https://api.telegram.org/bot{settings.telegram_bot_token}"

    @property
    def configured(self) -> bool:
        return bool(self.settings.telegram_bot_token and self.settings.telegram_channel_id)

    def publish(self, text: str, disable_preview: bool = False) -> TelegramResult:
        if not self.configured:
            return TelegramResult(
                ok=True,
                skipped=True,
                error="Telegram non configuré (TELEGRAM_BOT_TOKEN / TELEGRAM_CHANNEL_ID)",
            )

        payload = {
            "chat_id": self.settings.telegram_channel_id,
            "text": text[:4000],
            "disable_web_page_preview": disable_preview,
        }
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(f"{self.base}/sendMessage", json=payload)
                data = resp.json()
                if not data.get("ok"):
                    return TelegramResult(ok=False, error=str(data))
                msg_id = str(data["result"]["message_id"])
                return TelegramResult(ok=True, message_id=msg_id)
        except Exception as exc:  # noqa: BLE001
            return TelegramResult(ok=False, error=str(exc))
