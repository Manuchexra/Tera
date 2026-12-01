import uuid
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from app.modules.telegram.client import telegram_client


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _update(update_id: int, chat_id: str, text: str) -> dict:
    return {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "chat": {"id": int(chat_id)},
            "text": text,
        },
    }


@pytest.mark.asyncio
async def test_bot_commands(
    client: AsyncClient,
    owner_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_sales import _setup_for_sale

    send_message = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(telegram_client, "send_message", send_message)
    _, store_id, _ = await _setup_for_sale(client, owner_token)
    chat_id = str(uuid.uuid4().int % 10**10)

    response = await client.post(
        f"/api/v1/telegram/stores/{store_id}/link",
        params={"chat_id": chat_id},
        headers=_auth(owner_token),
    )
    assert response.status_code == 200, response.text

    for update_id, command in enumerate(
        ("/start", "/debt", "/sales", "/payments", "/help"), start=1
    ):
        response = await client.post(
            "/api/v1/telegram/webhook",
            json=_update(update_id, chat_id, command),
        )
        assert response.status_code == 200, response.text

    messages = [call.args[1] for call in send_message.await_args_list]
    assert any("Savdolar yo'q" in message for message in messages)
    assert any("To'lovlar yo'q" in message for message in messages)


@pytest.mark.asyncio
async def test_sale_receipt_objection_button_creates_objection(
    client: AsyncClient,
    owner_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_sales import _setup_for_sale

    send_message = AsyncMock(return_value={"ok": True})
    answer_callback_query = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(telegram_client, "send_message", send_message)
    monkeypatch.setattr(
        telegram_client, "answer_callback_query", answer_callback_query
    )

    product_id, store_id, agent_token = await _setup_for_sale(client, owner_token)
    chat_id = str(uuid.uuid4().int % 10**10)
    response = await client.post(
        f"/api/v1/telegram/stores/{store_id}/link",
        params={"chat_id": chat_id},
        headers=_auth(owner_token),
    )
    assert response.status_code == 200, response.text

    response = await client.post(
        "/api/v1/sales",
        json={
            "store_id": store_id,
            "items": [{"product_id": product_id, "quantity": 1}],
            "paid_cash": "10000.00",
        },
        headers=_auth(agent_token),
    )
    assert response.status_code == 201, response.text
    sale_id = response.json()["id"]

    response = await client.post(
        "/api/v1/telegram/webhook",
        json={
            "update_id": 10,
            "callback_query": {
                "id": "test-callback",
                "message": {"message_id": 1, "chat": {"id": int(chat_id)}},
                "data": f"objection:{sale_id}",
            },
        },
    )
    assert response.status_code == 200, response.text
    answer_callback_query.assert_awaited_once()

    response = await client.get(
        "/api/v1/telegram/objections",
        params={"store_id": store_id},
        headers=_auth(owner_token),
    )
    assert response.status_code == 200, response.text
    assert any(objection["sale_id"] == sale_id for objection in response.json())


@pytest.mark.asyncio
async def test_language_callback_saves_choice_for_next_messages(
    client: AsyncClient,
    owner_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_sales import _setup_for_sale

    send_message = AsyncMock(return_value={"ok": True})
    answer_callback_query = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(telegram_client, "send_message", send_message)
    monkeypatch.setattr(
        telegram_client, "answer_callback_query", answer_callback_query
    )
    _, store_id, _ = await _setup_for_sale(client, owner_token)
    chat_id = str(uuid.uuid4().int % 10**10)

    response = await client.post(
        f"/api/v1/telegram/stores/{store_id}/link",
        params={"chat_id": chat_id},
        headers=_auth(owner_token),
    )
    assert response.status_code == 200, response.text

    response = await client.post(
        "/api/v1/telegram/webhook",
        json={
            "update_id": 20,
            "callback_query": {
                "id": "language-callback",
                "message": {"message_id": 1, "chat": {"id": int(chat_id)}},
                "data": "lang:ru",
            },
        },
    )
    assert response.status_code == 200, response.text
    answer_callback_query.assert_awaited_once()
    assert "Язык изменён" in answer_callback_query.await_args.args[1]

    response = await client.post(
        "/api/v1/telegram/webhook",
        json=_update(21, chat_id, "/start"),
    )
    assert response.status_code == 200, response.text

    start_text = send_message.await_args.args[1]
    reply_markup = send_message.await_args.kwargs["reply_markup"]
    assert "Здравствуйте" in start_text
    assert "Продажи" in reply_markup["keyboard"][0][1]["text"]


@pytest.mark.asyncio
async def test_language_reply_button_changes_language(
    client: AsyncClient,
    owner_token: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.test_sales import _setup_for_sale

    send_message = AsyncMock(return_value={"ok": True})
    monkeypatch.setattr(telegram_client, "send_message", send_message)
    _, store_id, _ = await _setup_for_sale(client, owner_token)
    chat_id = str(uuid.uuid4().int % 10**10)

    response = await client.post(
        f"/api/v1/telegram/stores/{store_id}/link",
        params={"chat_id": chat_id},
        headers=_auth(owner_token),
    )
    assert response.status_code == 200, response.text

    response = await client.post(
        "/api/v1/telegram/webhook",
        json=_update(30, chat_id, "/language"),
    )
    assert response.status_code == 200, response.text
    keyboard = send_message.await_args.kwargs["reply_markup"]
    assert "keyboard" in keyboard
    assert "inline_keyboard" not in keyboard

    response = await client.post(
        "/api/v1/telegram/webhook",
        json=_update(31, chat_id, "🇷🇺 Русский"),
    )
    assert response.status_code == 200, response.text

    response = await client.post(
        "/api/v1/telegram/webhook",
        json=_update(32, chat_id, "/start"),
    )
    assert response.status_code == 200, response.text
    assert "Здравствуйте" in send_message.await_args.args[1]
