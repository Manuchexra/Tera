from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.raw_materials import service
from app.modules.raw_materials.schemas import (
    RawMaterialCreate,
    RawMaterialOut,
    RawMaterialUpdate,
)

router = APIRouter(prefix="/raw-materials", tags=["raw-materials"])


@router.get(
    "",
    response_model=list[RawMaterialOut],
    dependencies=[Depends(require_permission("reference.view"))],
)
async def list_raw_materials(
    db: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=200),
    is_active: bool | None = Query(default=None),
) -> list[RawMaterialOut]:
    items = await service.list_raw_materials(db, search=search, is_active=is_active)
    return [RawMaterialOut.model_validate(item) for item in items]


@router.post(
    "",
    response_model=RawMaterialOut,
    status_code=201,
    dependencies=[Depends(require_permission("reference.create"))],
)
async def create_raw_material(
    payload: RawMaterialCreate, db: AsyncSession = Depends(get_db)
) -> RawMaterialOut:
    material = await service.create_raw_material(db, payload)
    return RawMaterialOut.model_validate(material)


@router.get(
    "/{material_id}",
    response_model=RawMaterialOut,
    dependencies=[Depends(require_permission("reference.view"))],
)
async def get_raw_material(
    material_id: UUID, db: AsyncSession = Depends(get_db)
) -> RawMaterialOut:
    material = await service.get_raw_material(db, material_id)
    return RawMaterialOut.model_validate(material)


@router.patch(
    "/{material_id}",
    response_model=RawMaterialOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def update_raw_material(
    material_id: UUID, payload: RawMaterialUpdate, db: AsyncSession = Depends(get_db)
) -> RawMaterialOut:
    material = await service.update_raw_material(db, material_id, payload)
    return RawMaterialOut.model_validate(material)


@router.delete(
    "/{material_id}",
    response_model=RawMaterialOut,
    dependencies=[Depends(require_permission("reference.archive"))],
)
async def archive_raw_material(
    material_id: UUID, db: AsyncSession = Depends(get_db)
) -> RawMaterialOut:
    material = await service.archive_raw_material(db, material_id)
    return RawMaterialOut.model_validate(material)