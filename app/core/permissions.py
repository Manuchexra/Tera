from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import PermissionDeniedError, UnauthorizedError
from app.core.security import decode_token

# Rol → ruxsatlar xaritasi. Keyinchalik bazadan ham yuklash mumkin.
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "owner": {"*"},
    "accountant": {
        "finance.view", "finance.cash_handover.accept", "finance.expenses.create",
        "debts.view", "debts.payment.create", "reports.view", "events.view",
        "reference.view", "prices.view", "purchases.view", "stock.view", "production.view",
        "loadings.view",
        "route.view",
        "sales.view", "debts.view", "debts.payment.create",
        "returns.view",
        "dayclosing.view", "dayclosing.receive", "dayclosing.finalize",
        "finance.view", "finance.expenses.create", "finance.cash_handover.accept", "finance.bank.import", "finance.bank.match",
        "telegram.view", "telegram.objection.resolve",
        "reports.view",
        "approvals.view","approvals.resolve",
        "sync.view", "sync.resolve",
    },
    "warehouse": {
        "purchases.create", "stock.view", "stock.count.create", "stock.count.submit",
        "loadings.create", "loadings.send", "returns.inspect", "writeoffs.create",
        "reference.view", "reference.create", "reference.update", 
        "prices.view", "purchases.create", "purchases.view",
        "stock.view", "stock.count.create", "stock.count.submit", "production.view",
        "loadings.view", "loadings.create",
        "route.view",
        "sales.view", "debts.view",
        "returns.view", "returns.inspect",
        "dayclosing.view",
        "finance.view", "finance.expenses.create",
        "telegram.view",
        "reports.view",
        "approvals.view", "approvals.create",
        "sync.push", "sync.pull","sync.view",
    },
    "packer": {
        "production.create", "production.post", "stock.view", "reference.view",
        "prices.view", "purchases.view", "stock.view",
        "production.create", "production.view", "production.post", "stock.view", "reference.view",
        "loadings.view",
        "sales.view",
        "returns.view",
        "approvals.view",
        "sync.push", "sync.pull", "sync.view",
    },
    "agent": {
        "sales.create", "sales.view_own", "debts.payment.create", "returns.declare",
        "loadings.accept", "dayclosing.submit", "route.view", "reference.view", "prices.view",
        "loadings.view", "loadings.accept",
        "route.view",
        "sales.view", "sales.view_own", "sales.create", "debts.view", "debts.payment.create",
        "returns.view", "returns.declare",
        "dayclosing.view", "dayclosing.submit",
        "finance.expenses.create", "finance.cash_handover.create", "finance.cash_handover.accept",
        "telegram.view", "telegram.objection.create",
        "approvals.view",
        "sync.push", "sync.pull", "sync.view", "sync.resolve",
    },
}

bearer_scheme = HTTPBearer(auto_error=False)


def _user_permissions(roles: list[str]) -> set[str]:
    perms: set[str] = set()
    for role in roles:
        perms |= ROLE_PERMISSIONS.get(role, set())
    return perms


def has_permission(roles: list[str], required: str) -> bool:
    perms = _user_permissions(roles)
    if "*" in perms:
        return True
    return required in perms


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> dict:
    if credentials is None:
        raise UnauthorizedError()
    token = credentials.credentials
    payload = decode_token(token, expected_type="access")
    return {
        "user_id": payload["sub"],
        "device_id": payload.get("device_id"),
        "roles": payload.get("roles", []),
    }


CurrentUser = Annotated[dict, Depends(get_current_user)]
DBSession = Annotated[AsyncSession, Depends(get_db)]


def require_permission(required: str) -> Callable:
    async def _checker(user: CurrentUser) -> dict:
        if not has_permission(user["roles"], required):
            raise PermissionDeniedError(f"Ruxsat yo'q: {required}")
        return user

    return _checker