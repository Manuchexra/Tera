"""Telegram xabar shablonlari (uz, ru, en)."""

from decimal import Decimal


def _fmt(amount: Decimal | str) -> str:
    """1 000 000.00 → '1 000 000'"""
    if isinstance(amount, str):
        amount = Decimal(amount)
    s = f"{amount:,.2f}".replace(",", " ").replace(".00", "")
    return s


def sale_receipt(
    language: str,
    company_name: str,
    date_str: str,
    items: list[dict],
    total: str,
    paid: str,
    debt: str,
    total_debt: str,
    due_date: str,
    phone: str,
) -> str:
    if language == "ru":
        header = f"<b>{company_name}</b> | {date_str}"
        items_text = "\n".join(
            f"{i['name']} — {i['qty']} шт × {_fmt(i['price'])} = {_fmt(i['total'])}"
            for i in items
        )
        footer = (
            f"\n{'─' * 20}\n"
            f"Итого: {_fmt(total)} сум\n\n"
            f"Оплачено: {_fmt(paid)} сум\n"
            f"Долг: {_fmt(debt)} сум\n\n"
            f"Общий долг: {_fmt(total_debt)} сум\n"
            f"Срок оплаты: {due_date}\n\n"
            f"Если ошибка — звоните: {phone}"
        )
        return f"{header}\n\n{items_text}{footer}"

    if language == "en":
        header = f"<b>{company_name}</b> | {date_str}"
        items_text = "\n".join(
            f"{i['name']} — {i['qty']} pcs × {_fmt(i['price'])} = {_fmt(i['total'])}"
            for i in items
        )
        footer = (
            f"\n{'─' * 20}\n"
            f"Total: {_fmt(total)} sum\n\n"
            f"Paid: {_fmt(paid)} sum\n"
            f"Debt: {_fmt(debt)} sum\n\n"
            f"Total debt: {_fmt(total_debt)} sum\n"
            f"Due date: {due_date}\n\n"
            f"If error — call: {phone}"
        )
        return f"{header}\n\n{items_text}{footer}"

    # uz (default)
    header = f"<b>{company_name}</b> | {date_str}"
    items_text = "\n".join(
        f"{i['name']} — {i['qty']} ta × {_fmt(i['price'])} = {_fmt(i['total'])}"
        for i in items
    )
    footer = (
        f"\n{'─' * 20}\n"
        f"Jami: {_fmt(total)} so'm\n\n"
        f"To'landi: {_fmt(paid)} so'm\n"
        f"Qarzga qoldi: {_fmt(debt)} so'm\n\n"
        f"Umumiy qarzingiz: {_fmt(total_debt)} so'm\n"
        f"To'lov muddati: {due_date}\n\n"
        f"Xato bo'lsa qo'ng'iroq qiling: {phone}"
    )
    return f"{header}\n\n{items_text}{footer}"


def payment_confirmation(
    language: str, amount: str, remaining: str, date_str: str
) -> str:
    if language == "ru":
        return (
            f"<b>Платёж принят</b>\n\n"
            f"Сумма: {_fmt(amount)} сум\n"
            f"Остаток долга: {_fmt(remaining)} сум\n"
            f"Дата: {date_str}"
        )
    if language == "en":
        return (
            f"<b>Payment received</b>\n\n"
            f"Amount: {_fmt(amount)} sum\n"
            f"Remaining debt: {_fmt(remaining)} sum\n"
            f"Date: {date_str}"
        )
    return (
        f"<b>To'lov qabul qilindi</b>\n\n"
        f"Summa: {_fmt(amount)} so'm\n"
        f"Qolgan qarz: {_fmt(remaining)} so'm\n"
        f"Sana: {date_str}"
    )


def debt_reminder(
    language: str, total_debt: str, due_date: str, days_left: int
) -> str:
    if language == "ru":
        return (
            f"<b>Напоминание о долге</b>\n\n"
            f"Общий долг: {_fmt(total_debt)} сум\n"
            f"Срок оплаты: {due_date}\n"
            f"Осталось дней: {days_left}"
        )
    if language == "en":
        return (
            f"<b>Debt reminder</b>\n\n"
            f"Total debt: {_fmt(total_debt)} sum\n"
            f"Due date: {due_date}\n"
            f"Days left: {days_left}"
        )
    return (
        f"<b>Qarz eslatmasi</b>\n\n"
        f"Umumiy qarz: {_fmt(total_debt)} so'm\n"
        f"To'lov muddati: {due_date}\n"
        f"Qolgan kunlar: {days_left}"
    )


def dispute_resolved(
    language: str, sale_date: str, decision: str, note: str
) -> str:
    if language == "ru":
        return (
            f"<b>Спор решён</b>\n\n"
            f"Продажа: {sale_date}\n"
            f"Решение: {decision}\n"
            f"Примечание: {note}"
        )
    if language == "en":
        return (
            f"<b>Dispute resolved</b>\n\n"
            f"Sale: {sale_date}\n"
            f"Decision: {decision}\n"
            f"Note: {note}"
        )
    return (
        f"<b>Nizo hal qilindi</b>\n\n"
        f"Savdo: {sale_date}\n"
        f"Qaror: {decision}\n"
        f"Izoh: {note}"
    )