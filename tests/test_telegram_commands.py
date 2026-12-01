from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.telegram import service
from app.modules.telegram.client import telegram_client
from app.modules.stores.models import StoreLanguageEnum


@pytest.mark.asyncio
async def test_sales_command_sends_recent_sales(monkeypatch: pytest.MonkeyPatch) -> None:
    db = AsyncMock()
    db.scalar.return_value = SimpleNamespace(store_id="store-id")
    db.get.return_value = SimpleNamespace(language=StoreLanguageEnum.UZ)
    db.scalars.side_effect = [
        [
            SimpleNamespace(
                id=uuid4(),
                occurred_at=datetime(2026, 11, 30, 12, 30, tzinfo=timezone.utc),
                net_amount=Decimal("12500.00"),
                debt_amount=Decimal("0.00"),
            )
        ],
        [],
    ]
    send_message = AsyncMock()
    monkeypatch.setattr(telegram_client, "send_message", send_message)

    await service.handle_webhook_update(
        db, {"message": {"chat": {"id": 123}, "text": "/sales@shop_bot"}}
    )

    send_message.assert_awaited_once()
    assert send_message.await_args.args[0] == "123"
    assert "30.11.2026 12:30" in send_message.await_args.args[1]
    assert "12500.00 so'm" in send_message.await_args.args[1]


@pytest.mark.asyncio
async def test_payments_command_sends_recent_payments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = AsyncMock()
    db.scalar.return_value = SimpleNamespace(store_id="store-id")
    db.get.return_value = SimpleNamespace(language=StoreLanguageEnum.UZ)
    db.scalars.return_value = [
        SimpleNamespace(
            occurred_at=datetime(2026, 11, 29, 9, 15, tzinfo=timezone.utc),
            amount=Decimal("7500.50"),
            payment_type="cash",
        )
    ]
    send_message = AsyncMock()
    monkeypatch.setattr(telegram_client, "send_message", send_message)

    await service.handle_webhook_update(
        db, {"message": {"chat": {"id": 123}, "text": "/payments"}}
    )

    send_message.assert_awaited_once()
    assert "29.11.2026 09:15" in send_message.await_args.args[1]
    assert "7500.50 so'm (naqd)" in send_message.await_args.args[1]


@pytest.mark.asyncio
async def test_sales_command_reports_when_history_is_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = AsyncMock()
    db.scalar.return_value = SimpleNamespace(store_id="store-id")
    db.get.return_value = SimpleNamespace(language=StoreLanguageEnum.UZ)
    db.scalars.return_value = []
    send_message = AsyncMock()
    monkeypatch.setattr(telegram_client, "send_message", send_message)

    await service.handle_webhook_update(
        db, {"message": {"chat": {"id": 123}, "text": "/sales"}}
    )

    assert send_message.await_args.args[1] == "Savdolar yo'q"


@pytest.mark.asyncio
async def test_sale_notification_includes_objection_button(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store_id = uuid4()
    sale_id = uuid4()
    product_id = uuid4()
    sale = SimpleNamespace(
        id=sale_id,
        store_id=store_id,
        occurred_at=datetime(2026, 11, 30, 12, 30, tzinfo=timezone.utc),
        net_amount=Decimal("10000.00"),
        paid_cash=Decimal("10000.00"),
        paid_card=Decimal("0.00"),
        debt_amount=Decimal("0.00"),
    )
    store = SimpleNamespace(
        telegram_chat_id="123",
        language=StoreLanguageEnum.UZ,
    )
    item = SimpleNamespace(
        product_id=product_id,
        quantity=1,
        unit_price=Decimal("10000.00"),
        total_price=Decimal("10000.00"),
    )
    db = AsyncMock()
    db.get.side_effect = [sale, store, SimpleNamespace(name="Mahsulot")]
    db.scalars.return_value = [item]
    send_message = AsyncMock()
    monkeypatch.setattr(service, "send_message", send_message)
    monkeypatch.setattr(
        service, "get_store_debt_summary", AsyncMock(return_value={"total_debt": "0"})
    )

    await service.notify_sale_created(db, sale_id)

    markup = send_message.await_args.kwargs["reply_markup"]
    assert markup["inline_keyboard"][0][0]["callback_data"] == f"objection:{sale_id}"


@pytest.mark.asyncio
async def test_objection_callback_creates_objection_and_replies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store_id = uuid4()
    sale_id = uuid4()
    db = AsyncMock()
    db.scalar.return_value = SimpleNamespace(store_id=store_id)
    db.get.return_value = SimpleNamespace(language=StoreLanguageEnum.UZ)
    create_objection = AsyncMock()
    answer_callback_query = AsyncMock()
    send_message = AsyncMock()
    monkeypatch.setattr(service, "create_objection", create_objection)
    monkeypatch.setattr(telegram_client, "answer_callback_query", answer_callback_query)
    monkeypatch.setattr(telegram_client, "send_message", send_message)

    await service.handle_webhook_update(
        db,
        {
            "callback_query": {
                "id": "callback-id",
                "message": {"chat": {"id": 123}},
                "data": f"objection:{sale_id}",
            }
        },
    )

    create_objection.assert_awaited_once()
    objection_payload = create_objection.await_args.args[1]
    assert objection_payload.store_id == store_id
    assert objection_payload.sale_id == sale_id
    answer_callback_query.assert_awaited_once()
    send_message.assert_awaited_once()
    assert send_message.await_args.args[0] == "123"
