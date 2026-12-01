from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.purchases.models import PaymentTypeEnum, PurchaseTypeEnum


class PurchaseCreate(BaseModel):
    type: PurchaseTypeEnum
    supplier_id: UUID
    raw_material_id: UUID | None = None
    packaging_material_id: UUID | None = None
    quantity: Decimal = Field(..., gt=0)
    unit_price: Decimal = Field(..., ge=0)
    road_expense: Decimal = Field(default=Decimal("0.00"), ge=0)
    payment_type: PaymentTypeEnum
    paid_amount: Decimal = Field(..., ge=0)
    note: str | None = Field(default=None, max_length=2000)
    receipt_image_url: str | None = Field(default=None, max_length=500)
    event_id: UUID | None = None
    occurred_at: datetime | None = None

    @model_validator(mode="after")
    def _validate(self) -> "PurchaseCreate":
        if self.type == PurchaseTypeEnum.RAW_MATERIAL:
            if self.raw_material_id is None:
                raise ValueError("Xom ashyo xaridi uchun raw_material_id majburiy")
            if self.packaging_material_id is not None:
                raise ValueError("Xom ashyo xaridida packaging_material_id bo'lmasligi kerak")
        else:
            if self.packaging_material_id is None:
                raise ValueError("Qadoq xaridi uchun packaging_material_id majburiy")
            if self.raw_material_id is not None:
                raise ValueError("Qadoq xaridida raw_material_id bo'lmasligi kerak")
            if self.road_expense > 0:
                raise ValueError("Qadoq xaridida yo'l xarajati bo'lmaydi")
        return self


class PurchaseOut(BaseModel):
    id: UUID
    type: PurchaseTypeEnum
    supplier_id: UUID
    raw_material_id: UUID | None
    packaging_material_id: UUID | None
    quantity: Decimal
    unit_price: Decimal
    total_amount: Decimal
    road_expense: Decimal
    landed_cost: Decimal
    payment_type: PaymentTypeEnum
    paid_amount: Decimal
    debt_amount: Decimal
    note: str | None
    receipt_image_url: str | None
    occurred_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}