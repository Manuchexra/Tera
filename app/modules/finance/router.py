from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.finance import service
from app.modules.finance.schemas import (
    BankAccountOut,
    BankStatementImport,
    BankTransactionOut,
    CashHandoverAccept,
    CashHandoverCreate,
    CashHandoverOut,
    CashLedgerOut,
    CashOverviewOut,
    ExpenseCreate,
    ExpenseOut,
    MatchBankTransactionRequest,
    ProfitOut,
)

router = APIRouter(prefix="/finance", tags=["finance"])


@router.get(
    "/cash/overview",
    response_model=CashOverviewOut,
    dependencies=[Depends(require_permission("finance.view"))],
)
async def get_cash_overview(db: AsyncSession = Depends(get_db)) -> CashOverviewOut:
    data = await service.get_cash_overview(db)
    return CashOverviewOut(**data)


@router.get(
    "/cash/ledger",
    response_model=list[CashLedgerOut],
    dependencies=[Depends(require_permission("finance.view"))],
)
async def list_cash_ledger(
    db: AsyncSession = Depends(get_db),
    on_date: date | None = Query(default=None, alias="date"),
    limit: int = Query(default=200, ge=1, le=1000),
) -> list[CashLedgerOut]:
    items = await service.list_cash_ledger(db, on_date=on_date, limit=limit)
    return [CashLedgerOut.model_validate(e) for e in items]


@router.post(
    "/expenses",
    response_model=ExpenseOut,
    status_code=201,
    dependencies=[Depends(require_permission("finance.expenses.create"))],
)
async def create_expense(
    payload: ExpenseCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ExpenseOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    expense = await service.create_expense(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    return ExpenseOut.model_validate(expense)


@router.get(
    "/expenses",
    response_model=list[ExpenseOut],
    dependencies=[Depends(require_permission("finance.view"))],
)
async def list_expenses(
    db: AsyncSession = Depends(get_db),
    on_date: date | None = Query(default=None, alias="date"),
    limit: int = Query(default=200, ge=1, le=1000),
) -> list[ExpenseOut]:
    items = await service.list_expenses(db, on_date=on_date, limit=limit)
    return [ExpenseOut.model_validate(e) for e in items]


@router.post(
    "/cash-handovers",
    response_model=CashHandoverOut,
    status_code=201,
    dependencies=[Depends(require_permission("finance.cash_handover.create"))],
)
async def create_handover(
    payload: CashHandoverCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> CashHandoverOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    handover = await service.create_handover(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    return CashHandoverOut.model_validate(handover)


@router.post(
    "/cash-handovers/{handover_id}/accept",
    response_model=CashHandoverOut,
    dependencies=[Depends(require_permission("finance.cash_handover.accept"))],
)
async def accept_handover(
    handover_id: UUID,
    payload: CashHandoverAccept,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> CashHandoverOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    handover = await service.accept_handover(
        db, handover_id, payload, user_id=user_uuid, device_id=device_uuid
    )
    return CashHandoverOut.model_validate(handover)


@router.get(
    "/cash-handovers",
    response_model=list[CashHandoverOut],
    dependencies=[Depends(require_permission("finance.view"))],
)
async def list_handovers(
    db: AsyncSession = Depends(get_db),
    status: str | None = Query(default=None),
) -> list[CashHandoverOut]:
    items = await service.list_handovers(db, status=status)
    return [CashHandoverOut.model_validate(h) for h in items]


@router.get(
    "/bank/accounts",
    response_model=list[BankAccountOut],
    dependencies=[Depends(require_permission("finance.view"))],
)
async def get_bank_accounts(db: AsyncSession = Depends(get_db)) -> list[BankAccountOut]:
    items = await service.get_bank_accounts(db)
    return [BankAccountOut.model_validate(a) for a in items]


@router.post(
    "/bank/statements/import",
    response_model=list[BankTransactionOut],
    status_code=201,
    dependencies=[Depends(require_permission("finance.bank.import"))],
)
async def import_bank_statement(
    payload: BankStatementImport,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> list[BankTransactionOut]:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    txs = await service.import_bank_statement(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    return [BankTransactionOut.model_validate(t) for t in txs]


@router.get(
    "/bank/transactions/unmatched",
    response_model=list[BankTransactionOut],
    dependencies=[Depends(require_permission("finance.view"))],
)
async def list_unmatched(db: AsyncSession = Depends(get_db)) -> list[BankTransactionOut]:
    items = await service.list_unmatched_bank_transactions(db)
    return [BankTransactionOut.model_validate(t) for t in items]


@router.post(
    "/bank/transactions/{tx_id}/match",
    response_model=BankTransactionOut,
    dependencies=[Depends(require_permission("finance.bank.match"))],
)
async def match_bank_transaction(
    tx_id: UUID,
    payload: MatchBankTransactionRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> BankTransactionOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    tx = await service.match_bank_transaction(
        db, tx_id, payload.payment_id, user_id=user_uuid, device_id=device_uuid
    )
    return BankTransactionOut.model_validate(tx)


@router.get(
    "/profit",
    response_model=ProfitOut,
    dependencies=[Depends(require_permission("finance.view"))],
)
async def get_profit(
    db: AsyncSession = Depends(get_db),
    month: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
) -> ProfitOut:
    data = await service.get_profit(db, month)
    return ProfitOut(**data)