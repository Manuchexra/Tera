"""Telegram Bot API bilan ishlash uchun yengil client."""

from typing import Any

import httpx

from app.core.config import settings


class TelegramClient:
    def __init__(self, token: str | None = None):
        self.token = token if token is not None else settings.telegram_bot_token
        self.base_url = f"https://api.telegram.org/bot{self.token}"

    def _is_configured(self) -> bool:
        return bool(self.token)

    async def send_message(
        self,
        chat_id: str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Xabar yuborish."""
        if not self._is_configured():
            return {"ok": False, "description": "Bot token yo'q"}

        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    f"{self.base_url}/sendMessage", json=payload
                )
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": f"HTTP xato: {exc}"}

    async def answer_callback_query(
        self, callback_query_id: str, text: str = ""
    ) -> dict[str, Any]:
        """Inline tugma bosilganda javob (majburiy, aks holda tugma 'loading' bo'lib qoladi)."""
        if not self._is_configured():
            return {"ok": False}

        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
            payload["show_alert"] = False

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    f"{self.base_url}/answerCallbackQuery", json=payload
                )
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": str(exc)}

    async def set_webhook(self, url: str) -> dict[str, Any]:
        """Webhook URL ni o'rnatish."""
        if not self._is_configured():
            return {"ok": False}

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    f"{self.base_url}/setWebhook",
                    json={"url": url, "allowed_updates": ["message", "callback_query"]},
                )
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": str(exc)}

    async def delete_webhook(self) -> dict[str, Any]:
        """Webhook ni o'chirish (polling uchun)."""
        if not self._is_configured():
            return {"ok": False}

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(f"{self.base_url}/deleteWebhook")
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": str(exc)}

    async def get_webhook_info(self) -> dict[str, Any]:
        """Webhook holatini tekshirish."""
        if not self._is_configured():
            return {"ok": False}

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(f"{self.base_url}/getWebhookInfo")
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": str(exc)}

    async def get_me(self) -> dict[str, Any]:
        """Bot ma'lumotlarini olish."""
        if not self._is_configured():
            return {"ok": False}

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(f"{self.base_url}/getMe")
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": str(exc)}

    async def send_photo(
        self,
        chat_id: str,
        photo_url: str,
        caption: str | None = None,
    ) -> dict[str, Any]:
        """Rasm yuborish (URL orqali)."""
        if not self._is_configured():
            return {"ok": False}

        payload: dict[str, Any] = {"chat_id": chat_id, "photo": photo_url}
        if caption:
            payload["caption"] = caption
            payload["parse_mode"] = "HTML"

        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.post(
                    f"{self.base_url}/sendPhoto", json=payload
                )
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": str(exc)}

    async def edit_message_reply_markup(
        self,
        chat_id: str,
        message_id: int,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Mavjud xabarning tugmalarini o'zgartirish (masalan, e'tiroz yuborilgandan keyin)."""
        if not self._is_configured():
            return {"ok": False}

        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "reply_markup": reply_markup or {"inline_keyboard": []},
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(
                    f"{self.base_url}/editMessageReplyMarkup", json=payload
                )
                return resp.json()
        except httpx.HTTPError as exc:
            return {"ok": False, "description": str(exc)}


# Global instance — butun ilova bo'ylab ishlatiladi
telegram_client = TelegramClient()