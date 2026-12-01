from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.packaging_materials import service
from app.modules.packaging_materials.models import PackagingTypeEnum
from app.modules.packaging_materials.schemas import (
    PackagingMaterialCreate,
    PackagingMaterialOut,
    PackagingMaterialUpdate,
)

router = APIRouter(prefix="/packaging-materials", tags=["packaging-materials"])


@router.get(
    "",
    response_model=list[PackagingMaterialOut],
    dependencies=[Depends(require_permission("reference.view"))],
)
async def list_packaging_materials(
    db: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=200),
    type_filter: PackagingTypeEnum | None = Query(default=None, alias="type"),
    is_active: bool | None = Query(default=None),
) -> list[PackagingMaterialOut]:
    items = await service.list_packaging_materials(
        db, search=search, type_filter=type_filter, is_active=is_active
    )
    return [PackagingMaterialOut.model_validate(item) for item in items]


@router.post(
    "",
    response_model=PackagingMaterialOut,
    status_code=201,
    dependencies=[Depends(require_permission("reference.create"))],
)
async def create_packaging_material(
    payload: PackagingMaterialCreate, db: AsyncSession = Depends(get_db)
) -> PackagingMaterialOut:
    material = await service.create_packaging_material(db, payload)
    return PackagingMaterialOut.model_validate(material)


@router.get(
    "/{material_id}",
    response_model=PackagingMaterialOut,
    dependencies=[Depends(require_permission("reference.view"))],
)
async def get_packaging_material(
    material_id: UUID, db: AsyncSession = Depends(get_db)
) -> PackagingMaterialOut:
    material = await service.get_packaging_material(db, material_id)
    return PackagingMaterialOut.model_validate(material)


@router.patch(
    "/{material_id}",
    response_model=PackagingMaterialOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def update_packaging_material(
    material_id: UUID, payload: PackagingMaterialUpdate, db: AsyncSession = Depends(get_db)
) -> PackagingMaterialOut:
    material = await service.update_packaging_material(db, material_id, payload)
    return PackagingMaterialOut.model_validate(material)


@router.delete(
    "/{material_id}",
    response_model=PackagingMaterialOut,
    dependencies=[Depends(require_permission("reference.archive"))],
)
async def archive_packaging_material(
    material_id: UUID, db: AsyncSession = Depends(get_db)
) -> PackagingMaterialOut:
    material = await service.archive_packaging_material(db, material_id)
    return PackagingMaterialOut.model_validate(material)