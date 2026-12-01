from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.products import service
from app.modules.products.schemas import (
    ProductCreate,
    ProductMaterialIn,
    ProductOut,
    ProductUpdate,
)

router = APIRouter(prefix="/products", tags=["products"])


@router.get(
    "",
    response_model=list[ProductOut],
    dependencies=[Depends(require_permission("reference.view"))],
)
async def list_products(
    db: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=200),
    raw_material_id: UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
) -> list[ProductOut]:
    items = await service.list_products(
        db, search=search, raw_material_id=raw_material_id, is_active=is_active
    )
    return [ProductOut.model_validate(item) for item in items]


@router.post(
    "",
    response_model=ProductOut,
    status_code=201,
    dependencies=[Depends(require_permission("reference.create"))],
)
async def create_product(
    payload: ProductCreate, db: AsyncSession = Depends(get_db)
) -> ProductOut:
    product = await service.create_product(db, payload)
    return ProductOut.model_validate(product)


@router.get(
    "/{product_id}",
    response_model=ProductOut,
    dependencies=[Depends(require_permission("reference.view"))],
)
async def get_product(product_id: UUID, db: AsyncSession = Depends(get_db)) -> ProductOut:
    product = await service.get_product(db, product_id)
    return ProductOut.model_validate(product)


@router.patch(
    "/{product_id}",
    response_model=ProductOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def update_product(
    product_id: UUID, payload: ProductUpdate, db: AsyncSession = Depends(get_db)
) -> ProductOut:
    product = await service.update_product(db, product_id, payload)
    return ProductOut.model_validate(product)


@router.put(
    "/{product_id}/materials",
    response_model=ProductOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def replace_materials(
    product_id: UUID, items: list[ProductMaterialIn], db: AsyncSession = Depends(get_db)
) -> ProductOut:
    product = await service.replace_materials(db, product_id, items)
    return ProductOut.model_validate(product)


@router.delete(
    "/{product_id}",
    response_model=ProductOut,
    dependencies=[Depends(require_permission("reference.archive"))],
)
async def archive_product(
    product_id: UUID, db: AsyncSession = Depends(get_db)
) -> ProductOut:
    product = await service.archive_product(db, product_id)
    return ProductOut.model_validate(product)