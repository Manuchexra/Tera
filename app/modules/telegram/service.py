import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.products.models import Product
from app.modules.sales.models import Debt, DebtStatusEnum, Payment, Sale, SaleItem
from app.modules.stores.models import Store, StoreLanguageEnum
from app.modules.telegram.client import telegram_client
from app.modules.telegram.keyboards import (
    language_keyboard,
    main_menu_keyboard,
    sale_receipt_keyboard,
)
from app.modules.telegram.models import (
    TelegramLink,
    TelegramMessage,
    TelegramMessageTypeEnum,
    TelegramObjection,
    TelegramObjectionStatusEnum,
)
from app.modules.telegram.schemas import (
    TelegramObjectionCreate,
    TelegramObjectionResolve,
)


# ---------------------------------------------------------------------------
# Yordamchi
# ---------------------------------------------------------------------------

def _format_amount(amount: Decimal) -> str:
    formatted = f"{amount:,.2f}".replace(",", " ")
    return formatted[:-3] if formatted.endswith(".00") else formatted


def _text(lang: str, key: str) -> str:
    texts = {
        "choose_language": {
            "uz": "Tilni tanlang:",
            "ru": "Выберите язык:",
            "en": "Choose language:",
        },
        "language_changed_uz": {
            "uz": "✅ Til o'zgartirildi: O'zbekcha",
            "ru": "✅ Язык изменён: Узбекский",
            "en": "✅ Language changed: Uzbek",
        },
        "language_changed_ru": {
            "uz": "✅ Til o'zgartirildi: Ruscha",
            "ru": "✅ Язык изменён: Русский",
            "en": "✅ Language changed: Russian",
        },
        "language_changed_en": {
            "uz": "✅ Til o'zgartirildi: Inglizcha",
            "ru": "✅ Язык изменён: Английский",
            "en": "✅ Language changed: English",
        },
        "objection_received": {
            "uz": "✅ E'tirozingiz qabul qilindi. Tez orada bog'lanamiz.",
            "ru": "✅ Ваше возражение принято. Мы скоро свяжемся.",
            "en": "✅ Your objection has been received. We will contact you soon.",
        },
        "objection_invalid": {
            "uz": "E'tiroz havolasi noto'g'ri.",
            "ru": "Неверная ссылка возражения.",
            "en": "Invalid objection link.",
        },
        "not_linked": {
            "uz": "Do'kon botga ulanmagan.",
            "ru": "Магазин не подключён к боту.",
            "en": "Store is not linked to the bot.",
        },
    }
    return texts.get(key, {}).get(lang, texts.get(key, {}).get("uz", ""))


# ---------------------------------------------------------------------------
# Do'konni ulash
# ---------------------------------------------------------------------------

async def link_store(
    db: AsyncSession, store_id: UUID, chat_id: str, username: str | None = None
) -> TelegramLink:
    store = await db.get(Store, store_id)
    if store is None:
        raise NotFoundError("Do'kon topilmadi")

    existing = await db.scalar(
        select(TelegramLink).where(TelegramLink.store_id == store_id)
    )
    if existing is not None:
        existing.chat_id = chat_id
        existing.username = username
        existing.is_active = True
        existing.linked_at = datetime.now(UTC)
        await db.flush()
        store.telegram_chat_id = chat_id
        store.telegram_linked_at = datetime.now(UTC)
        await db.flush()
        return existing

    link = TelegramLink(
        store_id=store_id, chat_id=chat_id, username=username, is_active=True
    )
    db.add(link)
    await db.flush()

    store.telegram_chat_id = chat_id
    store.telegram_linked_at = datetime.now(UTC)
    await db.flush()
    return link


# ---------------------------------------------------------------------------
# Xabar yuborish
# ---------------------------------------------------------------------------

async def send_message(
    db: AsyncSession,
    *,
    store_id: UUID,
    message_type: TelegramMessageTypeEnum,
    text: str,
    reference_type: str | None = None,
    reference_id: UUID | None = None,
    reply_markup: dict[str, Any] | None = None,
) -> TelegramMessage:
    link = await db.scalar(
        select(TelegramLink).where(
            TelegramLink.store_id == store_id, TelegramLink.is_active.is_(True)
        )
    )

    msg = TelegramMessage(
        store_id=store_id,
        chat_id=link.chat_id if link else "",
        message_type=message_type,
        text=text,
        reference_type=reference_type,
        reference_id=reference_id,
    )
    db.add(msg)
    await db.flush()

    if link is None:
        msg.delivery_error = "Do'kon botga ulanmagan"
        await db.flush()
        return msg

    try:
        result = await telegram_client.send_message(
            link.chat_id, text, reply_markup=reply_markup
        )
        if result.get("ok"):
            msg.is_delivered = True
            msg.delivered_at = datetime.now(UTC)
        else:
            msg.delivery_error = result.get("description", "Yuborishda xato")
    except Exception as exc:
        msg.delivery_error = str(exc)

    await db.flush()
    return msg


# ---------------------------------------------------------------------------
# Qarz ma'lumotlari
# ---------------------------------------------------------------------------

async def get_store_debt_summary(db: AsyncSession, store_id: UUID) -> dict:
    store = await db.get(Store, store_id)
    if store is None:
        raise NotFoundError("Do'kon topilmadi")

    debts = await db.scalars(
        select(Debt).where(
            Debt.store_id == store_id,
            Debt.status.in_([DebtStatusEnum.OPEN, DebtStatusEnum.PARTIALLY_PAID]),
        )
    )
    debts_list = list(debts)
    total_debt = sum((d.remaining_amount for d in debts_list), Decimal("0.00"))

    return {
        "store_id": store_id,
        "store_name": store.name,
        "total_debt": str(total_debt),
        "open_debts_count": len(debts_list),
    }


# ---------------------------------------------------------------------------
# E'tirozlar
# ---------------------------------------------------------------------------

async def create_objection(
    db: AsyncSession, payload: TelegramObjectionCreate
) -> TelegramObjection:
    store = await db.get(Store, payload.store_id)
    if store is None:
        raise NotFoundError("Do'kon topilmadi")

    if payload.sale_id is not None:
        sale = await db.get(Sale, payload.sale_id)
        if sale is None:
            raise NotFoundError("Sotuv topilmadi")
        if sale.store_id != payload.store_id:
            raise ConflictError("Sotuv boshqa do'konga tegishli")

    objection = TelegramObjection(
        store_id=payload.store_id,
        sale_id=payload.sale_id,
        status=TelegramObjectionStatusEnum.PENDING,
        text=payload.text,
        photo_url=payload.photo_url,
    )
    db.add(objection)
    await db.flush()
    return objection


async def list_objections(
    db: AsyncSession,
    *,
    store_id: UUID | None = None,
    status: TelegramObjectionStatusEnum | None = None,
) -> list[TelegramObjection]:
    stmt = select(TelegramObjection).order_by(TelegramObjection.created_at.desc())
    if store_id is not None:
        stmt = stmt.where(TelegramObjection.store_id == store_id)
    if status is not None:
        stmt = stmt.where(TelegramObjection.status == status)
    result = await db.scalars(stmt)
    return list(result)


async def resolve_objection(
    db: AsyncSession,
    objection_id: UUID,
    payload: TelegramObjectionResolve,
    *,
    user_id: UUID,
) -> TelegramObjection:
    obj = await db.get(TelegramObjection, objection_id)
    if obj is None:
        raise NotFoundError("E'tiroz topilmadi")
    if obj.status != TelegramObjectionStatusEnum.PENDING:
        raise ConflictError(f"E'tiroz allaqachon hal qilingan: {obj.status.value}")

    obj.status = payload.status
    obj.resolution_note = payload.resolution_note
    obj.resolved_by = user_id
    obj.resolved_at = datetime.now(UTC)
    await db.flush()
    await notify_dispute_resolved(db, obj.id)
    return obj


# ---------------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------------

async def handle_webhook_update(
    db: AsyncSession, update: dict
) -> None:
    # Inline callback
    callback = update.get("callback_query")
    if callback:
        await _handle_callback(db, callback)
        return

    message = update.get("message")
    if not message:
        return

    chat_id = str(message.get("chat", {}).get("id"))
    text = message.get("text", "").strip()
    command = text.split(maxsplit=1)[0].split("@", 1)[0] if text.startswith("/") else ""

    link = await db.scalar(
        select(TelegramLink).where(TelegramLink.chat_id == chat_id)
    )
    if link is None:
        await telegram_client.send_message(
            chat_id,
            "Assalomu alaykum!\n\n"
            "Sizning do'koningiz botga ulanmagan.\n"
            f"Sizning chat ID: <code>{chat_id}</code>\n\n"
            "Iltimos, kompaniya bilan bog'lanib, do'koningizni ulang.",
        )
        return

    store = await db.get(Store, link.store_id)
    if store is None:
        return
    lang = store.language.value if store.language else "uz"

    language_options = {
        "🇺🇿 O'zbekcha": StoreLanguageEnum.UZ,
        "🇷🇺 Русский": StoreLanguageEnum.RU,
        "🇬🇧 English": StoreLanguageEnum.EN,
    }
    selected_language = language_options.get(text)
    if selected_language is not None:
        store.language = selected_language
        await db.flush()
        selected_lang = selected_language.value
        await telegram_client.send_message(
            chat_id,
            _text(selected_lang, f"language_changed_{selected_lang}"),
            reply_markup=main_menu_keyboard(selected_lang),
        )
        return

    # Til tanlash
    if command == "/language" or text in ("🌐 Til", "🌐 Язык", "🌐 Language"):
        await telegram_client.send_message(
            chat_id,
            _text(lang, "choose_language"),
            reply_markup=language_keyboard(),
        )
        return

    # /start
    if command == "/start":
        summary = await get_store_debt_summary(db, link.store_id)
        response = _menu_text(lang, store.name, summary)
        await telegram_client.send_message(
            chat_id, response, reply_markup=main_menu_keyboard(lang)
        )

    elif command == "/debt" or text in ("💰 Qarz", "💰 Долг", "💰 Debt"):
        summary = await get_store_debt_summary(db, link.store_id)
        await telegram_client.send_message(chat_id, _debt_text(lang, summary))

    elif command == "/sales" or text in ("📦 Savdolar", "📦 Продажи", "📦 Sales"):
        await telegram_client.send_message(chat_id, await _sales_text(db, link.store_id, lang))

    elif command == "/payments" or text in ("💳 To'lovlar", "💳 Платежи", "💳 Payments"):
        await telegram_client.send_message(chat_id, await _payments_text(db, link.store_id, lang))

    elif command == "/returns" or text in ("↩️ Qaytimlar", "↩️ Возвраты", "↩️ Returns"):
        await telegram_client.send_message(chat_id, await _returns_text(db, link.store_id, lang))

    elif command == "/contact" or text in ("📞 Aloqa", "📞 Контакт", "📞 Contact"):
        await telegram_client.send_message(chat_id, _contact_text(lang))

    elif command == "/help":
        await telegram_client.send_message(
            chat_id, _help_text(lang), reply_markup=main_menu_keyboard(lang)
        )

    else:
        await telegram_client.send_message(chat_id, _unknown_text(lang, text))


async def _handle_callback(db: AsyncSession, callback: dict[str, Any]) -> None:
    callback_id = callback.get("id")
    message = callback.get("message") or {}
    chat_id = message.get("chat", {}).get("id")
    data = callback.get("data", "")

    if chat_id is None:
        if callback_id:
            await telegram_client.answer_callback_query(callback_id)
        return

    chat_id = str(chat_id)
    link = await db.scalar(
        select(TelegramLink).where(TelegramLink.chat_id == chat_id)
    )
    if link is None:
        if callback_id:
            await telegram_client.answer_callback_query(
                callback_id, _text("uz", "not_linked")
            )
        return

    store = await db.get(Store, link.store_id)
    lang = store.language.value if store and store.language else "uz"

    # Til o'zgartirish
    if data.startswith("lang:"):
        new_lang = data.split(":", 1)[1]
        if new_lang in ("uz", "ru", "en") and store is not None:
            store.language = StoreLanguageEnum(new_lang)
            await db.flush()
            if callback_id:
                await telegram_client.answer_callback_query(
                    callback_id, _text(new_lang, f"language_changed_{new_lang}")
                )
            await telegram_client.send_message(
                chat_id,
                _text(new_lang, f"language_changed_{new_lang}"),
                reply_markup=main_menu_keyboard(new_lang),
            )
        elif callback_id:
            await telegram_client.answer_callback_query(callback_id)
        return

    # E'tiroz bildirish
    if data.startswith("objection:"):
        try:
            sale_id = UUID(data.split(":", 1)[1])
        except ValueError:
            if callback_id:
                await telegram_client.answer_callback_query(
                    callback_id, _text(lang, "objection_invalid")
                )
            return
        await create_objection(
            db,
            TelegramObjectionCreate(
                store_id=link.store_id,
                sale_id=sale_id,
                text="Bot orqali e'tiroz",
            ),
        )
        if callback_id:
            await telegram_client.answer_callback_query(
                callback_id, _text(lang, "objection_received")
            )
        await telegram_client.send_message(
            chat_id, _text(lang, "objection_received")
        )
        return

    if data == "obj_cancel":
        if callback_id:
            await telegram_client.answer_callback_query(callback_id, "❌")
        return

    if callback_id:
        await telegram_client.answer_callback_query(callback_id)


# ---------------------------------------------------------------------------
# Matn shablonlari
# ---------------------------------------------------------------------------

def _menu_text(lang: str, store_name: str, summary: dict) -> str:
    if lang == "ru":
        return (
            f"Здравствуйте, {store_name}!\n\n"
            f"Ваш долг: {summary['total_debt']} сум\n"
            f"Открытых долгов: {summary['open_debts_count']}\n\n"
            # f"Команды:\n"
            # f"/debt — состояние долга\n"
            # f"/sales — последние продажи\n"
            # f"/payments — история платежей\n"
            # f"/returns — возвраты\n"
            # f"/contact — контакт\n"
            # f"/language — язык\n"
            # f"/help — помощь"
        )
    if lang == "en":
        return (
            f"Hello, {store_name}!\n\n"
            f"Your debt: {summary['total_debt']} sum\n"
            f"Open debts: {summary['open_debts_count']}\n\n"
            # f"Commands:\n"
            # f"/debt — debt status\n"
            # f"/sales — recent sales\n"
            # f"/payments — payment history\n"
            # f"/returns — returns\n"
            # f"/contact — contact\n"
            # f"/language — language\n"
            # f"/help — help"
        )
    return (
        f"Assalomu alaykum, {store_name}!\n\n"
        f"Sizning qarzingiz: {summary['total_debt']} so'm\n"
        f"Ochiq qarzlar: {summary['open_debts_count']} ta\n\n"
        # f"Buyruqlar:\n"
        # f"/debt — qarz holati\n"
        # f"/sales — oxirgi savdolar\n"
        # f"/payments — to'lovlar tarixi\n"
        # f"/returns — qaytimlar\n"
        # f"/contact — aloqa\n"
        # f"/language — til\n"
        # f"/help — yordam"
    )


def _debt_text(lang: str, summary: dict) -> str:
    if lang == "ru":
        return (
            f"Общий долг: {summary['total_debt']} сум\n"
            f"Открытых долгов: {summary['open_debts_count']}"
        )
    if lang == "en":
        return (
            f"Total debt: {summary['total_debt']} sum\n"
            f"Open debts: {summary['open_debts_count']}"
        )
    return (
        f"Umumiy qarz: {summary['total_debt']} so'm\n"
        f"Ochiq qarzlar: {summary['open_debts_count']} ta"
    )


def _help_text(lang: str) -> str:
    if lang == "ru":
        return (
            "Команды:\n"
            "/start — начало\n"
            "/debt — состояние долга\n"
            "/sales — последние продажи\n"
            "/payments — история платежей\n"
            "/returns — возвраты\n"
            "/contact — контакт\n"
            "/language — язык\n"
            "/help — помощь"
        )
    if lang == "en":
        return (
            "Commands:\n"
            "/start — start\n"
            "/debt — debt status\n"
            "/sales — recent sales\n"
            "/payments — payment history\n"
            "/returns — returns\n"
            "/contact — contact\n"
            "/language — language\n"
            "/help — help"
        )
    return (
        "Buyruqlar:\n"
        "/start — boshlash\n"
        "/debt — qarz holati\n"
        "/sales — oxirgi savdolar\n"
        "/payments — to'lovlar tarixi\n"
        "/returns — qaytimlar\n"
        "/contact — aloqa\n"
        "/language — til\n"
        "/help — yordam"
    )


def _contact_text(lang: str) -> str:
    from app.core.config import settings

    phone = getattr(settings, "company_phone", "+998 XX XXX XX XX")
    if lang == "ru":
        return f"Контакт: {phone}"
    if lang == "en":
        return f"Contact: {phone}"
    return f"Aloqa: {phone}"


def _unknown_text(lang: str, text: str) -> str:
    if lang == "ru":
        return f"Неизвестная команда: {text}\n/help — список команд"
    if lang == "en":
        return f"Unknown command: {text}\n/help — command list"
    return f"Noma'lum buyruq: {text}\n/help — buyruqlar ro'yxati"


async def _sales_text(db: AsyncSession, store_id: UUID, lang: str) -> str:
    rows = await db.scalars(
        select(Sale)
        .where(Sale.store_id == store_id)
        .order_by(Sale.occurred_at.desc())
        .limit(10)
    )
    sales = list(rows)
    if not sales:
        return {"ru": "Нет продаж", "en": "No sales", "uz": "Savdolar yo'q"}[lang]

    lines = []
    for s in sales:
        items = await db.scalars(select(SaleItem).where(SaleItem.sale_id == s.id))
        item_count = sum(i.quantity for i in items)
        date_str = s.occurred_at.strftime("%d.%m.%Y %H:%M")
        if lang == "ru":
            lines.append(f"{date_str}: {item_count} шт, {s.net_amount} сум (долг: {s.debt_amount})")
        elif lang == "en":
            lines.append(f"{date_str}: {item_count} pcs, {s.net_amount} sum (debt: {s.debt_amount})")
        else:
            lines.append(f"{date_str}: {item_count} ta, {s.net_amount} so'm (qarz: {s.debt_amount})")

    header = {"ru": "Последние 10 продаж:", "en": "Last 10 sales:", "uz": "Oxirgi 10 savdo:"}[lang]
    return header + "\n\n" + "\n".join(lines)


async def _payments_text(db: AsyncSession, store_id: UUID, lang: str) -> str:
    rows = await db.scalars(
        select(Payment)
        .where(Payment.store_id == store_id)
        .order_by(Payment.occurred_at.desc())
        .limit(10)
    )
    payments = list(rows)
    if not payments:
        return {"ru": "Нет платежей", "en": "No payments", "uz": "To'lovlar yo'q"}[lang]

    lines = []
    for p in payments:
        date_str = p.occurred_at.strftime("%d.%m.%Y %H:%M")
        ptype = {"cash": "наличные" if lang == "ru" else "naqd", "card": "карта" if lang == "ru" else "karta"}.get(p.payment_type, p.payment_type)
        if lang == "ru":
            lines.append(f"{date_str}: {p.amount} сум ({ptype})")
        elif lang == "en":
            lines.append(f"{date_str}: {p.amount} sum ({p.payment_type})")
        else:
            lines.append(f"{date_str}: {p.amount} so'm ({ptype})")

    header = {"ru": "Последние 10 платежей:", "en": "Last 10 payments:", "uz": "Oxirgi 10 to'lov:"}[lang]
    return header + "\n\n" + "\n".join(lines)


async def _returns_text(db: AsyncSession, store_id: UUID, lang: str) -> str:
    from app.modules.returns.models import Return

    rows = await db.scalars(
        select(Return)
        .where(Return.store_id == store_id)
        .order_by(Return.declared_at.desc())
        .limit(10)
    )
    returns = list(rows)
    if not returns:
        return {"ru": "Нет возвратов", "en": "No returns", "uz": "Qaytimlar yo'q"}[lang]

    lines = []
    for r in returns:
        date_str = r.declared_at.strftime("%d.%m.%Y")
        status = r.status.value
        if lang == "ru":
            lines.append(f"{date_str}: {r.total_quantity} шт, {r.total_value} сум [{status}]")
        elif lang == "en":
            lines.append(f"{date_str}: {r.total_quantity} pcs, {r.total_value} sum [{status}]")
        else:
            lines.append(f"{date_str}: {r.total_quantity} ta, {r.total_value} so'm [{status}]")

    header = {"ru": "Последние 10 возвратов:", "en": "Last 10 returns:", "uz": "Oxirgi 10 qaytim:"}[lang]
    return header + "\n\n" + "\n".join(lines)


# ---------------------------------------------------------------------------
# Avtomatik bildirishnomalar
# ---------------------------------------------------------------------------

async def notify_sale_created(db: AsyncSession, sale_id: UUID) -> None:
    from app.modules.telegram.templates import sale_receipt

    sale = await db.get(Sale, sale_id)
    if sale is None:
        return
    store = await db.get(Store, sale.store_id)
    if store is None or not store.telegram_chat_id:
        return

    items = list(await db.scalars(select(SaleItem).where(SaleItem.sale_id == sale_id)))
    product_names = {}
    for item in items:
        product = await db.get(Product, item.product_id)
        if product:
            product_names[item.product_id] = product.name

    summary = await get_store_debt_summary(db, sale.store_id)
    date_str = sale.occurred_at.strftime("%d.%m.%Y, %H:%M")
    items_data = [
        {
            "name": product_names.get(i.product_id, str(i.product_id)),
            "qty": i.quantity,
            "price": i.unit_price,
            "total": i.total_price,
        }
        for i in items
    ]

    text = sale_receipt(
        language=store.language.value,
        company_name="Tera",
        date_str=date_str,
        items=items_data,
        total=str(sale.net_amount),
        paid=str(sale.paid_cash + sale.paid_card),
        debt=str(sale.debt_amount),
        total_debt=summary["total_debt"],
        due_date="—",
        phone=getattr(__import__("app.core.config", fromlist=["settings"]).settings, "company_phone", "+998 XX XXX XX XX"),
    )

    await send_message(
        db,
        store_id=sale.store_id,
        message_type=TelegramMessageTypeEnum.SALE_RECEIPT,
        text=text,
        reference_type="sale",
        reference_id=sale.id,
        reply_markup=sale_receipt_keyboard(str(sale.id), store.language.value),
    )


async def notify_payment_received(db: AsyncSession, payment_id: UUID) -> None:
    from app.modules.telegram.templates import payment_confirmation

    payment = await db.get(Payment, payment_id)
    if payment is None:
        return
    store = await db.get(Store, payment.store_id)
    if store is None or not store.telegram_chat_id:
        return

    summary = await get_store_debt_summary(db, payment.store_id)
    date_str = payment.occurred_at.strftime("%d.%m.%Y")

    text = payment_confirmation(
        language=store.language.value,
        amount=str(payment.amount),
        remaining=summary["total_debt"],
        date_str=date_str,
    )

    await send_message(
        db,
        store_id=payment.store_id,
        message_type=TelegramMessageTypeEnum.PAYMENT_CONFIRMATION,
        text=text,
        reference_type="payment",
        reference_id=payment.id,
    )


async def notify_return_accepted(db: AsyncSession, return_id: UUID) -> None:
    from app.modules.returns.models import Return

    ret = await db.get(Return, return_id)
    if ret is None:
        return
    store = await db.get(Store, ret.store_id)
    if store is None or not store.telegram_chat_id:
        return

    summary = await get_store_debt_summary(db, ret.store_id)
    if store.language.value == "ru":
        text = (
            f"<b>Возврат принят</b>\n\n"
            f"Количество: {ret.total_quantity} шт\n"
            f"Сумма: {ret.total_value} сум\n"
            f"Уменьшено долга: {ret.debt_reduced} сум\n"
            f"Остаток долга: {summary['total_debt']} сум"
        )
    elif store.language.value == "en":
        text = (
            f"<b>Return accepted</b>\n\n"
            f"Quantity: {ret.total_quantity} pcs\n"
            f"Value: {ret.total_value} sum\n"
            f"Debt reduced: {ret.debt_reduced} sum\n"
            f"Remaining debt: {summary['total_debt']} sum"
        )
    else:
        text = (
            f"<b>Qaytim qabul qilindi</b>\n\n"
            f"Miqdor: {ret.total_quantity} ta\n"
            f"Qiymat: {ret.total_value} so'm\n"
            f"Qarz kamaydi: {ret.debt_reduced} so'm\n"
            f"Qolgan qarz: {summary['total_debt']} so'm"
        )

    await send_message(
        db,
        store_id=ret.store_id,
        message_type=TelegramMessageTypeEnum.RETURN_NOTIFICATION,
        text=text,
        reference_type="return",
        reference_id=ret.id,
    )


async def notify_debt_reminder(
    db: AsyncSession, store_id: UUID, days_left: int
) -> None:
    from app.modules.telegram.templates import debt_reminder

    store = await db.get(Store, store_id)
    if store is None or not store.telegram_chat_id:
        return

    summary = await get_store_debt_summary(db, store_id)
    text = debt_reminder(
        language=store.language.value,
        total_debt=summary["total_debt"],
        due_date="—",
        days_left=days_left,
    )

    await send_message(
        db,
        store_id=store_id,
        message_type=TelegramMessageTypeEnum.DEBT_REMINDER,
        text=text,
    )


async def notify_dispute_resolved(db: AsyncSession, objection_id: UUID) -> None:
    from app.modules.telegram.templates import dispute_resolved

    obj = await db.get(TelegramObjection, objection_id)
    if obj is None:
        return
    store = await db.get(Store, obj.store_id)
    if store is None or not store.telegram_chat_id:
        return

    sale_date = "—"
    if obj.sale_id:
        sale = await db.get(Sale, obj.sale_id)
        if sale:
            sale_date = sale.occurred_at.strftime("%d.%m.%Y")

    decision_map = {
        "accepted": {"ru": "Принято", "en": "Accepted", "uz": "Qabul qilindi"},
        "rejected": {"ru": "Отклонено", "en": "Rejected", "uz": "Rad etildi"},
    }
    decision = decision_map.get(obj.status.value, {}).get(store.language.value, obj.status.value)

    text = dispute_resolved(
        language=store.language.value,
        sale_date=sale_date,
        decision=decision,
        note=obj.resolution_note or "—",
    )

    await send_message(
        db,
        store_id=obj.store_id,
        message_type=TelegramMessageTypeEnum.DISPUTE_RESOLVED,
        text=text,
        reference_type="objection",
        reference_id=obj.id,
    )