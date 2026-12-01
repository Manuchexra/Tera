"""Telegram tugmalari (reply va inline)."""

from typing import Any


def main_menu_keyboard(lang: str = "uz") -> dict[str, Any]:
    """Pastda doimiy tugmalar (Reply keyboard)."""
    if lang == "ru":
        buttons = [
            [{"text": "💰 Долг"}, {"text": "📦 Продажи"}],
            [{"text": "💳 Платежи"}, {"text": "↩️ Возвраты"}],
            [{"text": "📞 Контакт"}, {"text": "🌐 Язык"}],
        ]
    elif lang == "en":
        buttons = [
            [{"text": "💰 Debt"}, {"text": "📦 Sales"}],
            [{"text": "💳 Payments"}, {"text": "↩️ Returns"}],
            [{"text": "📞 Contact"}, {"text": "🌐 Language"}],
        ]
    else:
        buttons = [
            [{"text": "💰 Qarz"}, {"text": "📦 Savdolar"}],
            [{"text": "💳 To'lovlar"}, {"text": "↩️ Qaytimlar"}],
            [{"text": "📞 Aloqa"}, {"text": "🌐 Til"}],
        ]

    return {
        "keyboard": buttons,
        "resize_keyboard": True,
        "persistent": True,
    }


def language_keyboard() -> dict[str, Any]:
    """Til tanlash (reply keyboard; message update orqali keladi)."""
    return {
        "keyboard": [
            [
                {"text": "🇺🇿 O'zbekcha"},
                {"text": "🇷🇺 Русский"},
                {"text": "🇬🇧 English"},
            ]
        ],
        "resize_keyboard": True,
        "one_time_keyboard": True,
    }


def sale_receipt_keyboard(sale_id: str, lang: str = "uz") -> dict[str, Any]:
    """Sotuv cheki uchun inline tugmalar."""
    if lang == "ru":
        return {
            "inline_keyboard": [
                [{"text": "❗ Возразить", "callback_data": f"objection:{sale_id}"}],
            ]
        }
    elif lang == "en":
        return {
            "inline_keyboard": [
                [{"text": "❗ Object", "callback_data": f"objection:{sale_id}"}],
            ]
        }
    return {
        "inline_keyboard": [
            [{"text": "❗ E'tiroz bildirish", "callback_data": f"objection:{sale_id}"}],
        ]
    }


def objection_confirm_keyboard(objection_id: str, lang: str = "uz") -> dict[str, Any]:
    """E'tirozni tasdiqlash."""
    if lang == "ru":
        return {
            "inline_keyboard": [
                [
                    {"text": "✅ Отправить", "callback_data": f"obj_send:{objection_id}"},
                    {"text": "❌ Отмена", "callback_data": "obj_cancel"},
                ]
            ]
        }
    elif lang == "en":
        return {
            "inline_keyboard": [
                [
                    {"text": "✅ Send", "callback_data": f"obj_send:{objection_id}"},
                    {"text": "❌ Cancel", "callback_data": "obj_cancel"},
                ]
            ]
        }
    return {
        "inline_keyboard": [
            [
                {"text": "✅ Yuborish", "callback_data": f"obj_send:{objection_id}"},
                {"text": "❌ Bekor qilish", "callback_data": "obj_cancel"},
            ]
        ]
    }