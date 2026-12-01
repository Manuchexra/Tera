import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import write_event
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.packaging_materials.models import PackagingMaterial
from app.modules.production.models import (
    BatchMaterialUsage,
    BatchStatusEnum,
    ProductionBatch,
    ProductionBatchItem,
)
from app.modules.production.schemas import ProductionBatchCreate
from app.modules.products.models import Product, ProductMaterial
from app.modules.raw_materials.models import RawMaterial
from app.modules.stock.models import ItemTypeEnum, LocationTypeEnum, MovementDirectionEnum
from app.modules.stock.service import _apply_movement, get_balance


async def _generate_batch_number(db: AsyncSession, when: date) -> str:
    prefix = f"B-{when.strftime('%Y%m%d')}-"
    result = await db.scalars(
        select(ProductionBatch.batch_number).where(
            ProductionBatch.batch_number.like(f"{prefix}%")
        )
    )
    existing = list(result)
    seq = len(existing) + 1
    return f"{prefix}{seq:04d}"


async def _validate_raw_material(db: AsyncSession, material_id: UUID) -> RawMaterial:
    material = await db.get(RawMaterial, material_id)
    if material is None:
        raise NotFoundError("Xom ashyo topilmadi")
    if not material.is_active:
        raise ConflictError("Xom ashyo arxivlangan")
    return material


async def _validate_product(db: AsyncSession, product_id: UUID, raw_material_id: UUID) -> Product:
    product = await db.get(Product, product_id)
    if product is None:
        raise NotFoundError("Mahsulot topilmadi")
    if not product.is_active:
        raise ConflictError("Mahsulot arxivlangan")
    if product.raw_material_id != raw_material_id:
        raise ConflictError("Mahsulot boshqa xom ashyoga tegishli")
    return product


async def _compute_product_material_cost(
    db: AsyncSession, product_id: UUID, quantity: int
) -> tuple[Decimal, list[tuple[UUID, int, Decimal, Decimal]]]:
    """Mahsulot uchun kerakli qadoq materiallarini hisoblaydi."""
    rows = await db.scalars(
        select(ProductMaterial).where(ProductMaterial.product_id == product_id)
    )
    product_materials = list(rows)
    total_cost = Decimal("0")
    usages: list[tuple[UUID, int, Decimal, Decimal]] = []
    for pm in product_materials:
        material = await db.get(PackagingMaterial, pm.packaging_material_id)
        if material is None:
            raise NotFoundError(f"Qadoq materiali topilmadi: {pm.packaging_material_id}")
        required_qty = pm.quantity * quantity
        material_cost = material.unit_price * required_qty
        total_cost += material_cost
        usages.append((pm.packaging_material_id, required_qty, material.unit_price, material_cost))
    return total_cost, usages


async def _check_packaging_availability(
    db: AsyncSession, usages: list[tuple[UUID, int, Decimal, Decimal]]
) -> None:
    for material_id, required_qty, _, _ in usages:
        balance = await get_balance(
            db,
            location_type=LocationTypeEnum.PACKAGING_MATERIAL,
            location_id=None,
            item_type=ItemTypeEnum.PACKAGING_MATERIAL,
            item_id=material_id,
        )
        if balance < required_qty:
            material = await db.get(PackagingMaterial, material_id)
            name = material.name if material else str(material_id)
            raise ConflictError(
                f"Qadoq materiali yetarli emas: {name} "
                f"(kerak {required_qty}, bor {balance})"
            )


async def _check_raw_material_availability(
    db: AsyncSession, raw_material_id: UUID, required_kg: Decimal
) -> None:
    balance = await get_balance(
        db,
        location_type=LocationTypeEnum.RAW_MATERIAL,
        location_id=None,
        item_type=ItemTypeEnum.RAW_MATERIAL,
        item_id=raw_material_id,
    )
    if balance < required_kg:
        raise ConflictError(
            f"Xom ashyo yetarli emas (kerak {required_kg} kg, bor {balance} kg)"
        )


async def _get_avg_raw_material_cost(db: AsyncSession, raw_material_id: UUID) -> Decimal:
    """Xom ashyoning o'rtacha tortilgan narxini qaytaradi (so'm/kg).

    Hozircha barcha xaridlardan oddiy o'rtacha olinadi.
    Keyinroq v2 3.1 ga muvofiq FIFO yoki weighted average qo'shiladi.
    """
    from app.modules.purchases.models import Purchase, PurchaseTypeEnum

    rows = await db.scalars(
        select(Purchase).where(
            Purchase.type == PurchaseTypeEnum.RAW_MATERIAL,
            Purchase.raw_material_id == raw_material_id,
        )
    )
    purchases = list(rows)
    if not purchases:
        raise ConflictError(
            "Xom ashyo uchun xarid topilmadi — tannarxni hisoblab bo'lmaydi"
        )
    total_cost = sum((p.total_amount + p.road_expense for p in purchases), Decimal("0"))
    total_kg = sum((p.quantity for p in purchases), Decimal("0"))
    if total_kg == 0:
        raise ConflictError("Xom ashyo miqdori nolga teng")
    return total_cost / total_kg


def _compute_expiry_date(shelf_life_days: int, base_date: date) -> date | None:
    if shelf_life_days <= 0:
        return None
    return base_date + timedelta(days=shelf_life_days)


async def create_batch(
    db: AsyncSession,
    payload: ProductionBatchCreate,
    *,
    user_id: UUID,
    device_id: UUID | None = None,
) -> ProductionBatch:
    raw_material = await _validate_raw_material(db, payload.raw_material_id)

    # Validate products
    products: dict[UUID, Product] = {}
    total_output_grams = 0
    for item in payload.items:
        product = await _validate_product(db, item.product_id, payload.raw_material_id)
        products[item.product_id] = product
        total_output_grams += product.weight_grams * item.quantity

    if total_output_grams <= 0:
        raise ConflictError("Chiqish og'irligi nolga teng")

    # Compute shortfall
    input_grams = payload.input_weight_kg * Decimal("1000")
    total_output_kg = Decimal(total_output_grams) / Decimal("1000")
    total_yield_grams = input_grams - payload.waste_weight_kg * Decimal("1000")
    if total_yield_grams <= 0:
        raise ConflictError("Chiqindi kirim og'irligidan katta bo'lishi mumkin emas")

    shortfall_kg = payload.input_weight_kg - total_output_kg
    if shortfall_kg < 0:
        raise ConflictError(
            "Chiqish og'irligi kirim og'irligidan katta bo'lishi mumkin emas"
        )
    shortfall_percent = (shortfall_kg / payload.input_weight_kg * Decimal("100")).quantize(
        Decimal("0.0001")
    )

    # Check stock availability
    await _check_raw_material_availability(db, payload.raw_material_id, payload.input_weight_kg)

    # Packaging usages
    all_usages: list[tuple[UUID, int, Decimal, Decimal]] = []
    item_packaging_costs: dict[UUID, Decimal] = {}
    for item in payload.items:
        cost, usages = await _compute_product_material_cost(db, item.product_id, item.quantity)
        item_packaging_costs[item.product_id] = cost
        all_usages.extend(usages)
    await _check_packaging_availability(db, all_usages)

    # Merge duplicate material usages
    merged_usages: dict[UUID, tuple[int, Decimal, Decimal]] = {}
    for material_id, qty, price, cost in all_usages:
        if material_id in merged_usages:
            prev_qty, prev_price, prev_cost = merged_usages[material_id]
            merged_usages[material_id] = (prev_qty + qty, prev_price, prev_cost + cost)
        else:
            merged_usages[material_id] = (qty, price, cost)

    # Cost calculations
    avg_cost_per_kg = await _get_avg_raw_material_cost(db, payload.raw_material_id)
    total_raw_material_cost = (payload.input_weight_kg * avg_cost_per_kg).quantize(
        Decimal("0.0001")
    )
    total_output_weight_grams = Decimal(total_output_grams)
    cost_per_gram = (
        total_raw_material_cost / total_output_weight_grams
    ).quantize(Decimal("0.000001"))

    total_items_count = sum(i.quantity for i in payload.items)
    labor_per_unit = (
        payload.total_labor_cost / total_items_count if total_items_count > 0 else Decimal("0")
    ).quantize(Decimal("0.0001"))

    occurred_at = payload.occurred_at or datetime.now(UTC)
    event_id = payload.event_id or uuid.uuid4()

    batch_number = await _generate_batch_number(db, occurred_at.date())

    # Write event
    event = await write_event(
        db,
        event_type="production.batch.created",
        aggregate_type="production_batch",
        aggregate_id=event_id,
        occurred_at=occurred_at,
        event_id=event_id,
        payload={
            "batch_number": batch_number,
            "raw_material_id": str(payload.raw_material_id),
            "input_weight_kg": str(payload.input_weight_kg),
            "waste_weight_kg": str(payload.waste_weight_kg),
            "items": [
                {"product_id": str(i.product_id), "quantity": i.quantity}
                for i in payload.items
            ],
        },
        user_id=user_id,
        device_id=device_id,
    )

    batch = ProductionBatch(
        batch_number=batch_number,
        raw_material_id=payload.raw_material_id,
        input_weight_kg=payload.input_weight_kg,
        waste_weight_kg=payload.waste_weight_kg,
        total_output_weight_kg=total_output_kg,
        shortfall_kg=shortfall_kg,
        shortfall_percent=shortfall_percent,
        workers=payload.workers,
        work_duration_minutes=payload.work_duration_minutes,
        total_labor_cost=payload.total_labor_cost,
        labor_cost_per_unit=labor_per_unit,
        status=BatchStatusEnum.POSTED,
        event_id=event.id,
        occurred_at=occurred_at,
    )
    db.add(batch)
    await db.flush()

    # Batch items
    for item in payload.items:
        product = products[item.product_id]
        item_raw_cost = (
            cost_per_gram * Decimal(product.weight_grams) * item.quantity
        ).quantize(Decimal("0.0001"))
        item_labor_cost = (labor_per_unit * item.quantity).quantize(Decimal("0.0001"))
        item_pkg_cost = item_packaging_costs[item.product_id]
        item_total = item_raw_cost + item_labor_cost + item_pkg_cost

        batch_item = ProductionBatchItem(
            batch_id=batch.id,
            product_id=item.product_id,
            quantity=item.quantity,
            weight_per_unit_grams=product.weight_grams,
            total_weight_grams=product.weight_grams * item.quantity,
            raw_material_cost=item_raw_cost,
            packaging_cost=item_pkg_cost,
            labor_cost=item_labor_cost,
            total_cost=item_total,
            expiry_date=_compute_expiry_date(
                raw_material.shelf_life_days, occurred_at.date()
            ),
        )
        db.add(batch_item)

    # Material usages
    for material_id, (qty, price, cost) in merged_usages.items():
        usage = BatchMaterialUsage(
            batch_id=batch.id,
            packaging_material_id=material_id,
            quantity=qty,
            unit_price=price,
            total_cost=cost,
        )
        db.add(usage)

    await db.flush()

    # Stock movements
    await _apply_movement(
        db,
        event_id=event.id,
        direction=MovementDirectionEnum.OUT,
        location_type=LocationTypeEnum.RAW_MATERIAL,
        location_id=None,
        item_type=ItemTypeEnum.RAW_MATERIAL,
        item_id=payload.raw_material_id,
        quantity=payload.input_weight_kg,
        reference_type="production_batch",
        reference_id=batch.id,
        note=None,
        occurred_at=occurred_at,
    )
    for material_id, (qty, _, _) in merged_usages.items():
        await _apply_movement(
            db,
            event_id=event.id,
            direction=MovementDirectionEnum.OUT,
            location_type=LocationTypeEnum.PACKAGING_MATERIAL,
            location_id=None,
            item_type=ItemTypeEnum.PACKAGING_MATERIAL,
            item_id=material_id,
            quantity=Decimal(qty),
            reference_type="production_batch",
            reference_id=batch.id,
            note=None,
            occurred_at=occurred_at,
        )
    for item in payload.items:
        await _apply_movement(
            db,
            event_id=event.id,
            direction=MovementDirectionEnum.IN,
            location_type=LocationTypeEnum.FINISHED_GOODS,
            location_id=None,
            item_type=ItemTypeEnum.PRODUCT,
            item_id=item.product_id,
            quantity=Decimal(item.quantity),
            reference_type="production_batch",
            reference_id=batch.id,
            note=None,
            occurred_at=occurred_at,
        )

    return batch


async def list_batches(db: AsyncSession) -> list[ProductionBatch]:
    result = await db.scalars(
        select(ProductionBatch).order_by(ProductionBatch.occurred_at.desc())
    )
    return list(result)


async def get_batch(db: AsyncSession, batch_id: UUID) -> ProductionBatch:
    batch = await db.get(ProductionBatch, batch_id)
    if batch is None:
        raise NotFoundError("Partiya topilmadi")
    return batch


async def get_batch_items(db: AsyncSession, batch_id: UUID) -> list[ProductionBatchItem]:
    result = await db.scalars(
        select(ProductionBatchItem).where(ProductionBatchItem.batch_id == batch_id)
    )
    return list(result)


async def get_batch_materials(db: AsyncSession, batch_id: UUID) -> list[BatchMaterialUsage]:
    result = await db.scalars(
        select(BatchMaterialUsage).where(BatchMaterialUsage.batch_id == batch_id)
    )
    return list(result)


async def get_loss_benchmark(db: AsyncSession) -> dict:
    """Kam chiqish bo'yicha o'rtacha (tortilgan) hisoblaydi."""
    result = await db.scalars(select(ProductionBatch))
    batches = list(result)
    total_input = sum((b.input_weight_kg for b in batches), Decimal("0"))
    total_shortfall = sum((b.shortfall_kg for b in batches), Decimal("0"))
    if total_input == 0 or len(batches) < 8:
        return {
            "ready": False,
            "batch_count": len(batches),
            "total_input_kg": str(total_input),
        }
    weighted_avg = (total_shortfall / total_input * Decimal("100")).quantize(
        Decimal("0.0001")
    )
    return {
        "ready": True,
        "batch_count": len(batches),
        "total_input_kg": str(total_input),
        "weighted_avg_percent": str(weighted_avg),
    }