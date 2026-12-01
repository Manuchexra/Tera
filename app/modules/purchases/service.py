import uuid
from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.packaging_materials.models import PackagingMaterial
from app.modules.purchases.models import Purchase, PurchaseTypeEnum
from app.modules.purchases.schemas import PurchaseCreate
from app.modules.raw_materials.models import RawMaterial
from app.modules.suppliers.models import Supplier
from app.modules.stock.service import record_purchase_in


async def _validate_supplier(db: AsyncSession, supplier_id: UUID) -> Supplier:
    supplier = await db.get(Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError("Ta'minotchi topilmadi")
    if not supplier.is_active:
        raise ConflictError("Ta'minotchi arxivlangan")
    return supplier


async def _validate_raw_material(db: AsyncSession, material_id: UUID) -> RawMaterial:
    material = await db.get(RawMaterial, material_id)
    if material is None:
        raise NotFoundError("Xom ashyo topilmadi")
    if not material.is_active:
        raise ConflictError("Xom ashyo arxivlangan")
    return material


async def _validate_packaging_material(
    db: AsyncSession, material_id: UUID
) -> PackagingMaterial:
    material = await db.get(PackagingMaterial, material_id)
    if material is None:
        raise NotFoundError("Qadoq materiali topilmadi")
    if not material.is_active:
        raise ConflictError("Qadoq materiali arxivlangan")
    return material


def _compute_landed_cost(
    quantity: Decimal, total_amount: Decimal, road_expense: Decimal
) -> Decimal:
    if quantity == 0:
        return Decimal("0.0000")
    return (total_amount + road_expense) / quantity


def _compute_paid_debt(
    payable_amount: Decimal, paid_amount: Decimal
) -> tuple[Decimal, Decimal]:
    if paid_amount > payable_amount:
        raise ConflictError("To'langan summa jami summadan oshib ketdi")

    return paid_amount, payable_amount - paid_amount


async def list_purchases(
    db: AsyncSession,
    *,
    type_filter: PurchaseTypeEnum | None = None,
) -> list[Purchase]:
    stmt = select(Purchase).order_by(Purchase.occurred_at.desc())
    if type_filter is not None:
        stmt = stmt.where(Purchase.type == type_filter)
    result = await db.scalars(stmt)
    return list(result)


async def get_purchase(db: AsyncSession, purchase_id: UUID) -> Purchase:
    purchase = await db.get(Purchase, purchase_id)
    if purchase is None:
        raise NotFoundError("Xarid topilmadi")
    return purchase


async def create_purchase(
    db: AsyncSession,
    payload: PurchaseCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> Purchase:
    await _validate_supplier(db, payload.supplier_id)

    if payload.type == PurchaseTypeEnum.RAW_MATERIAL:
        await _validate_raw_material(db, payload.raw_material_id)  # type: ignore[arg-type]
    else:
        await _validate_packaging_material(db, payload.packaging_material_id)  # type: ignore[arg-type]

    total_amount = (payload.quantity * payload.unit_price).quantize(Decimal("0.01"))
    payable_amount = total_amount + payload.road_expense
    paid, debt = _compute_paid_debt(payable_amount, payload.paid_amount)
    landed_cost = _compute_landed_cost(payload.quantity, total_amount, payload.road_expense)

    event_id = payload.event_id or uuid.uuid4()
    occurred_at = payload.occurred_at or datetime.now(UTC)

    event = await write_event(
        db,
        event_type="purchase.created",
        aggregate_type="purchase",
        aggregate_id=event_id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "type": payload.type.value,
            "supplier_id": str(payload.supplier_id),
            "raw_material_id": str(payload.raw_material_id) if payload.raw_material_id else None,
            "packaging_material_id": str(payload.packaging_material_id)
            if payload.packaging_material_id
            else None,
            "quantity": str(payload.quantity),
            "unit_price": str(payload.unit_price),
            "total_amount": str(total_amount),
            "road_expense": str(payload.road_expense),
            "landed_cost": str(landed_cost),
            "payment_type": payload.payment_type.value,
            "paid_amount": str(paid),
            "debt_amount": str(debt),
        },
        user_id=user_id,
        device_id=device_id,
    )

    purchase = Purchase(
        type=payload.type,
        supplier_id=payload.supplier_id,
        raw_material_id=payload.raw_material_id,
        packaging_material_id=payload.packaging_material_id,
        quantity=payload.quantity,
        unit_price=payload.unit_price,
        total_amount=total_amount,
        road_expense=payload.road_expense,
        landed_cost=landed_cost,
        payment_type=payload.payment_type,
        paid_amount=paid,
        debt_amount=debt,
        note=payload.note,
        receipt_image_url=payload.receipt_image_url,
        event_id=event.id,
        occurred_at=occurred_at,
    )
    db.add(purchase)
    await db.flush()
    await record_purchase_in(
        db,
        event_id=event.id,
        purchase_type=payload.type.value,
        raw_material_id=payload.raw_material_id,
        packaging_material_id=payload.packaging_material_id,
        quantity=payload.quantity,
        purchase_id=purchase.id,
        occurred_at=occurred_at,
    )
    return purchase