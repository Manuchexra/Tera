from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.main import configure_telegram_webhook
from app.modules.telegram.client import telegram_client


@pytest.mark.asyncio
async def test_configure_telegram_webhook_skips_when_url_is_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_webhook = AsyncMock()
    monkeypatch.setattr(settings, "telegram_webhook_url", "")
    monkeypatch.setattr(telegram_client, "set_webhook", set_webhook)

    await configure_telegram_webhook()

    set_webhook.assert_not_awaited()


@pytest.mark.asyncio
async def test_configure_telegram_webhook_requires_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_webhook = AsyncMock()
    monkeypatch.setattr(settings, "telegram_webhook_url", "https://example.com/hook")
    monkeypatch.setattr(settings, "telegram_bot_token", "")
    monkeypatch.setattr(telegram_client, "set_webhook", set_webhook)

    with pytest.raises(RuntimeError, match="TELEGRAM_BOT_TOKEN is required"):
        await configure_telegram_webhook()

    set_webhook.assert_not_awaited()


@pytest.mark.asyncio
async def test_configure_telegram_webhook_reports_telegram_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_webhook = AsyncMock(
        return_value={"ok": False, "description": "invalid webhook URL"}
    )
    monkeypatch.setattr(settings, "telegram_webhook_url", "https://example.com/hook")
    monkeypatch.setattr(settings, "telegram_bot_token", "test-token")
    monkeypatch.setattr(telegram_client, "set_webhook", set_webhook)

    with pytest.raises(RuntimeError, match="invalid webhook URL"):
        await configure_telegram_webhook()

    set_webhook.assert_awaited_once_with("https://example.com/hook")