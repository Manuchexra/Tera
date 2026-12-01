from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.raw_materials.models import RawMaterial
from app.modules.raw_materials.schemas import RawMaterialCreate, RawMaterialUpdate


async def list_raw_materials(
    db: AsyncSession,
    *,
    search: str | None = None,
    is_active: bool | None = None,
) -> list[RawMaterial]:
    stmt = select(RawMaterial).order_by(RawMaterial.name)
    if search:
        pattern = f"%{search.lower()}%"
        stmt = stmt.where(or_(RawMaterial.name.ilike(pattern)))
    if is_active is not None:
        stmt = stmt.where(RawMaterial.is_active == is_active)
    result = await db.scalars(stmt)
    return list(result)


async def get_raw_material(db: AsyncSession, material_id: UUID) -> RawMaterial:
    material = await db.get(RawMaterial, material_id)
    if material is None:
        raise NotFoundError("Xom ashyo topilmadi")
    return material


async def create_raw_material(db: AsyncSession, payload: RawMaterialCreate) -> RawMaterial:
    exists = await db.scalar(select(RawMaterial).where(RawMaterial.name == payload.name))
    if exists is not None:
        raise ConflictError("Bu nomdagi xom ashyo allaqachon mavjud")
    material = RawMaterial(**payload.model_dump())
    db.add(material)
    await db.flush()
    await db.refresh(material)
    return material


async def update_raw_material(
    db: AsyncSession, material_id: UUID, payload: RawMaterialUpdate
) -> RawMaterial:
    material = await get_raw_material(db, material_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != material.name:
        exists = await db.scalar(
            select(RawMaterial).where(RawMaterial.name == data["name"], RawMaterial.id != material_id)
        )
        if exists is not None:
            raise ConflictError("Bu nomdagi xom ashyo allaqachon mavjud")
    for key, value in data.items():
        setattr(material, key, value)
    await db.flush()
    await db.refresh(material)
    return material


async def archive_raw_material(db: AsyncSession, material_id: UUID) -> RawMaterial:
    material = await get_raw_material(db, material_id)
    material.is_active = False
    await db.flush()
    await db.refresh(material)
    return material