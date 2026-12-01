from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.finance.models import CashMovementTypeEnum, ExpenseCategoryEnum


class ExpenseCreate(BaseModel):
    category: ExpenseCategoryEnum
    subcategory: str | None = Field(default=None, max_length=100)
    route: str | None = Field(default=None, max_length=200)
    amount: Decimal = Field(..., gt=0)
    note: str | None = Field(default=None, max_length=2000)
    receipt_url: str | None = Field(default=None, max_length=500)
    event_id: UUID | None = None
    occurred_at: datetime | None = None


class ExpenseOut(BaseModel):
    id: UUID
    category: ExpenseCategoryEnum
    subcategory: str | None
    route: str | None
    amount: Decimal
    paid_by: UUID
    note: str | None
    receipt_url: str | None
    occurred_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class CashLedgerOut(BaseModel):
    id: UUID
    movement_type: CashMovementTypeEnum
    amount: Decimal
    balance_after: Decimal
    reference_type: str
    reference_id: UUID
    note: str | None
    occurred_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class CashOverviewOut(BaseModel):
    current_balance: Decimal
    today_in: Decimal
    today_out: Decimal
    today_net: Decimal


class BankAccountOut(BaseModel):
    id: UUID
    name: str
    account_number: str | None
    balance: Decimal
    is_active: bool

    model_config = {"from_attributes": True}


class BankTransactionOut(BaseModel):
    id: UUID
    bank_account_id: UUID
    amount: Decimal
    direction: str
    description: str | None
    transaction_date: date
    matched_payment_id: UUID | None
    is_matched: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class BankStatementImportItem(BaseModel):
    amount: Decimal
    direction: str = Field(..., pattern=r"^(in|out)$")
    description: str | None = None
    transaction_date: date


class BankStatementImport(BaseModel):
    bank_account_id: UUID
    transactions: list[BankStatementImportItem]


class MatchBankTransactionRequest(BaseModel):
    payment_id: UUID


class CashHandoverCreate(BaseModel):
    declared_amount: Decimal = Field(..., ge=0)
    note: str | None = Field(default=None, max_length=2000)
    event_id: UUID | None = None


class CashHandoverAccept(BaseModel):
    counted_amount: Decimal = Field(..., ge=0)
    note: str | None = Field(default=None, max_length=2000)


class CashHandoverOut(BaseModel):
    id: UUID
    from_user_id: UUID
    to_user_id: UUID | None
    declared_amount: Decimal
    counted_amount: Decimal | None
    difference: Decimal | None
    status: str
    occurred_at: datetime
    accepted_at: datetime | None
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProfitOut(BaseModel):
    month: str
    total_sales: Decimal
    total_cost: Decimal
    gross_profit: Decimal
    total_expenses: Decimal
    total_shortfall: Decimal
    net_profit: Decimal