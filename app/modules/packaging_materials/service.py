from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.packaging_materials.models import PackagingMaterial, PackagingTypeEnum
from app.modules.packaging_materials.schemas import (
    PackagingMaterialCreate,
    PackagingMaterialUpdate,
)


async def list_packaging_materials(
    db: AsyncSession,
    *,
    search: str | None = None,
    type_filter: PackagingTypeEnum | None = None,
    is_active: bool | None = None,
) -> list[PackagingMaterial]:
    stmt = select(PackagingMaterial).order_by(PackagingMaterial.name)
    if search:
        pattern = f"%{search.lower()}%"
        stmt = stmt.where(PackagingMaterial.name.ilike(pattern))
    if type_filter is not None:
        stmt = stmt.where(PackagingMaterial.type == type_filter)
    if is_active is not None:
        stmt = stmt.where(PackagingMaterial.is_active == is_active)
    result = await db.scalars(stmt)
    return list(result)


async def get_packaging_material(db: AsyncSession, material_id: UUID) -> PackagingMaterial:
    material = await db.get(PackagingMaterial, material_id)
    if material is None:
        raise NotFoundError("Qadoq materiali topilmadi")
    return material


async def create_packaging_material(
    db: AsyncSession, payload: PackagingMaterialCreate
) -> PackagingMaterial:
    exists = await db.scalar(
        select(PackagingMaterial).where(PackagingMaterial.name == payload.name)
    )
    if exists is not None:
        raise ConflictError("Bu nomdagi qadoq materiali allaqachon mavjud")
    material = PackagingMaterial(**payload.model_dump())
    db.add(material)
    await db.flush()
    await db.refresh(material)
    return material


async def update_packaging_material(
    db: AsyncSession, material_id: UUID, payload: PackagingMaterialUpdate
) -> PackagingMaterial:
    material = await get_packaging_material(db, material_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != material.name:
        exists = await db.scalar(
            select(PackagingMaterial).where(
                PackagingMaterial.name == data["name"],
                PackagingMaterial.id != material_id,
            )
        )
        if exists is not None:
            raise ConflictError("Bu nomdagi qadoq materiali allaqachon mavjud")
    for key, value in data.items():
        setattr(material, key, value)
    await db.flush()
    await db.refresh(material)
    return material


async def archive_packaging_material(
    db: AsyncSession, material_id: UUID
) -> PackagingMaterial:
    material = await get_packaging_material(db, material_id)
    material.is_active = False
    await db.flush()
    await db.refresh(material)
    return material