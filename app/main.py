from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.redis import redis_client
from app.modules.telegram.client import telegram_client
from app.modules.auth.router import router as auth_router
from app.modules.users.router import router as users_router
from app.modules.raw_materials.router import router as raw_materials_router
from app.modules.packaging_materials.router import router as packaging_materials_router
from app.modules.products.router import router as products_router
from app.modules.suppliers.router import router as suppliers_router
from app.modules.stores.router import router as stores_router
from app.modules.agent_profiles.router import router as agent_profiles_router
from app.modules.prices.router import router as prices_router
from app.modules.purchases.router import router as purchases_router
from app.modules.stock.router import router as stock_router
from app.modules.production.router import router as production_router
from app.modules.loadings.router import router as loadings_router
from app.modules.agent.router import router as agent_router
from app.modules.sales.router import router as sales_router
from app.modules.returns.router import router as returns_router
from app.modules.day_closings.router import router as day_closings_router
from app.modules.finance.router import router as finance_router
from app.modules.telegram.router import router as telegram_router
from app.modules.reports.router import router as reports_router
from app.modules.approvals.router import router as approvals_router
from app.modules.sync.router import router as sync_router
from app.modules.notifications.router import router as notifications_router


async def configure_telegram_webhook() -> None:
    if not settings.telegram_webhook_url:
        return
    if not settings.telegram_bot_token:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is required when TELEGRAM_WEBHOOK_URL is configured"
        )

    result = await telegram_client.set_webhook(settings.telegram_webhook_url)
    if not result.get("ok"):
        description = result.get("description", "Telegram returned an unknown error")
        raise RuntimeError(f"Telegram webhook setup failed: {description}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await redis_client.ping()
    await configure_telegram_webhook()
    yield
    # Shutdown
    await redis_client.aclose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else [],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_V1 = "/api/v1"
app.include_router(auth_router, prefix=API_V1)
app.include_router(users_router, prefix=API_V1)
app.include_router(raw_materials_router, prefix=API_V1)
app.include_router(packaging_materials_router, prefix=API_V1)
app.include_router(products_router, prefix=API_V1)
app.include_router(suppliers_router, prefix=API_V1)
app.include_router(stores_router, prefix=API_V1)
app.include_router(agent_profiles_router, prefix=API_V1)
app.include_router(prices_router, prefix=API_V1)
app.include_router(purchases_router, prefix=API_V1)
app.include_router(stock_router, prefix=API_V1)
app.include_router(production_router, prefix=API_V1)
app.include_router(loadings_router, prefix=API_V1)
app.include_router(agent_router, prefix=API_V1)
app.include_router(sales_router, prefix=API_V1)
app.include_router(returns_router, prefix=API_V1)
app.include_router(day_closings_router, prefix=API_V1)
app.include_router(finance_router, prefix=API_V1)
app.include_router(telegram_router, prefix=API_V1)
app.include_router(reports_router, prefix=API_V1)
app.include_router(approvals_router, prefix=API_V1)
app.include_router(sync_router, prefix=API_V1)
app.include_router(notifications_router, prefix=API_V1)


@app.get("/health", tags=["health"])
async def health() -> dict:
    return {"status": "ok", "environment": settings.environment}