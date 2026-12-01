# Tera API

FastAPI backend uchun modulli boshlang‘ich arxitektura. Domen modullari hozircha
skelet holatida: ularda kerakli fayllar va namunaviy Pydantic sxemalari bor,
lekin biznes endpointlari va ma’lumotlar bazasi modellari hali yozilmagan.

## Ishga tushirish

PowerShell orqali:

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload
```

API `http://localhost:8000` manzilida ishlaydi. OpenAPI hujjatlari
`http://localhost:8000/docs`, health tekshiruvi esa `/health` manzilida.

PostgreSQL va Redis bilan Docker Compose orqali ishga tushirish:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

## Migratsiyalar

Yangi revision yaratish va migratsiyalarni qo‘llash:

```powershell
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

Boshlang‘ich `0001_event_foundation` migratsiyasi `users`, `roles`,
`permissions`, `role_permissions`, `user_roles`, `user_tasks`, `devices`,
`events` va `event_links` jadvallarini yaratadi. Migratsiyalarni qo‘llash uchun
PostgreSQL ishlayotgan bo‘lishi kerak.

`events.event_id` klient yuborgan takrorlanmas UUID bo‘lib, `write_event` takror
yuborilgan eventni ikkinchi marta yozmaydi. `occurred_at` biznes vaqtini
timezone bilan yuborish shart; `recorded_at` serverda belgilanadi.
`events` va `event_links` qatorlarini UPDATE/DELETE qilish PostgreSQL trigger
taqiqlaydi; tuzatishlar yangi event va `event_links` orqali ifodalanadi.

Yangi ORM modellarini Alembic metadata-siga kiritish uchun tegishli modelni
`migrations/env.py` ichida import qiling.

## Modul tuzilishi

`app/modules/<module>/` ichida:

- `router.py` — FastAPI route’lari
- `schemas.py` — request/response Pydantic modellari
- `models.py` — SQLAlchemy ORM modellari
- `service.py` — biznes qoidalari
- `deps.py` — modulga tegishli FastAPI dependency’lari

`app/core/` konfiguratsiya, ma’lumotlar bazasi, Redis, token/parol xavfsizligi,
permissions va event yozishni ta’minlaydi.

`SECRET_KEY` qiymatini `.env` ichida deploy uchun albatta almashtiring. `.env`
fayli Git nazoratiga kiritilmaydi.

Telegram bot uchun `.env` ichida `TELEGRAM_BOT_TOKEN` qiymatini BotFather
bergan token bilan to'ldiring. Ishlab turgan serverning HTTPS webhook manzilini
`TELEGRAM_WEBHOOK_URL` ga, masalan
`https://example.com/api/v1/telegram/webhook`, yozing. API ishga tushganda
webhook Telegram'ga avtomatik ro'yxatdan o'tadi; webhook URL berilmasa bu
sozlama bajarilmaydi.

Testlar:

```powershell
python -m pytest
```
