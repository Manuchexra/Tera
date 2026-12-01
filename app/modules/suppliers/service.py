from uuid import UUID

from sqlalchemy import delete, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.raw_materials.models import RawMaterial
from app.modules.suppliers.models import Supplier, supplier_raw_materials
from app.modules.suppliers.schemas import SupplierCreate, SupplierUpdate


async def _get_raw_material_ids(db: AsyncSession, supplier_id: UUID) -> list[UUID]:
    rows = await db.scalars(
        select(supplier_raw_materials.c.raw_material_id).where(
            supplier_raw_materials.c.supplier_id == supplier_id
        )
    )
    return list(rows)


async def _validate_raw_materials(db: AsyncSession, ids: list[UUID]) -> None:
    if not ids:
        return
    found = await db.scalars(select(RawMaterial.id).where(RawMaterial.id.in_(ids)))
    found_set = set(found)
    missing = [str(i) for i in ids if i not in found_set]
    if missing:
        raise NotFoundError(f"Xom ashyo topilmadi: {', '.join(missing)}")


async def _check_phone_unique(
    db: AsyncSession, phone: str | None, exclude_id: UUID | None = None
) -> None:
    if not phone:
        return
    stmt = select(Supplier).where(Supplier.phone == phone)
    if exclude_id is not None:
        stmt = stmt.where(Supplier.id != exclude_id)
    exists = await db.scalar(stmt)
    if exists is not None:
        raise ConflictError("Bu telefon raqami allaqachon ro'yxatdan o'tgan")


async def _set_raw_materials(db: AsyncSession, supplier_id: UUID, ids: list[UUID]) -> None:
    await db.execute(
        delete(supplier_raw_materials).where(supplier_raw_materials.c.supplier_id == supplier_id)
    )
    if ids:
        await db.execute(
            insert(supplier_raw_materials),
            [{"supplier_id": supplier_id, "raw_material_id": rid} for rid in ids],
        )
    await db.flush()


async def list_suppliers(
    db: AsyncSession,
    *,
    search: str | None = None,
    is_active: bool | None = None,
) -> list[Supplier]:
    stmt = select(Supplier).order_by(Supplier.name)
    if search:
        pattern = f"%{search.lower()}%"
        stmt = stmt.where(Supplier.name.ilike(pattern))
    if is_active is not None:
        stmt = stmt.where(Supplier.is_active == is_active)
    result = await db.scalars(stmt)
    return list(result)


async def get_supplier(db: AsyncSession, supplier_id: UUID) -> Supplier:
    supplier = await db.get(Supplier, supplier_id)
    if supplier is None:
        raise NotFoundError("Ta'minotchi topilmadi")
    return supplier


async def create_supplier(db: AsyncSession, payload: SupplierCreate) -> tuple[Supplier, list[UUID]]:
    await _validate_raw_materials(db, payload.raw_material_ids)
    await _check_phone_unique(db, payload.phone)
    supplier = Supplier(
        name=payload.name,
        phone=payload.phone,
        address=payload.address,
        description=payload.description,
    )
    db.add(supplier)
    await db.flush()
    await _set_raw_materials(db, supplier.id, payload.raw_material_ids)
    await db.refresh(supplier)
    return supplier, payload.raw_material_ids


async def update_supplier(
    db: AsyncSession, supplier_id: UUID, payload: SupplierUpdate
) -> Supplier:
    supplier = await get_supplier(db, supplier_id)
    data = payload.model_dump(exclude_unset=True)
    if "phone" in data and data["phone"] != supplier.phone:
        await _check_phone_unique(db, data["phone"], exclude_id=supplier_id)
    for key, value in data.items():
        setattr(supplier, key, value)
    await db.flush()
    await db.refresh(supplier)
    return supplier


async def replace_raw_materials(
    db: AsyncSession, supplier_id: UUID, ids: list[UUID]
) -> tuple[Supplier, list[UUID]]:
    supplier = await get_supplier(db, supplier_id)
    await _validate_raw_materials(db, ids)
    await _set_raw_materials(db, supplier_id, ids)
    return supplier, ids


async def archive_supplier(db: AsyncSession, supplier_id: UUID) -> Supplier:
    supplier = await get_supplier(db, supplier_id)
    supplier.is_active = False
    await db.flush()
    await db.refresh(supplier)
    return supplier


async def get_supplier_with_materials(
    db: AsyncSession, supplier_id: UUID
) -> tuple[Supplier, list[UUID]]:
    supplier = await get_supplier(db, supplier_id)
    ids = await _get_raw_material_ids(db, supplier_id)
    return supplier, ids