from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import require_permission
from app.modules.suppliers import service
from app.modules.suppliers.schemas import (
    SupplierCreate,
    SupplierOut,
    SupplierUpdate,
)

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


def _to_out(supplier, raw_material_ids: list[UUID]) -> SupplierOut:
    return SupplierOut(
        id=supplier.id,
        name=supplier.name,
        phone=supplier.phone,
        address=supplier.address,
        description=supplier.description,
        is_active=supplier.is_active,
        raw_material_ids=raw_material_ids,
        created_at=supplier.created_at,
        updated_at=supplier.updated_at,
    )


@router.get(
    "",
    response_model=list[SupplierOut],
    dependencies=[Depends(require_permission("reference.view"))],
)
async def list_suppliers(
    db: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=200),
    is_active: bool | None = Query(default=None),
) -> list[SupplierOut]:
    items = await service.list_suppliers(db, search=search, is_active=is_active)
    out = []
    for s in items:
        _, ids = await service.get_supplier_with_materials(db, s.id)
        out.append(_to_out(s, ids))
    return out


@router.post(
    "",
    response_model=SupplierOut,
    status_code=201,
    dependencies=[Depends(require_permission("reference.create"))],
)
async def create_supplier(
    payload: SupplierCreate, db: AsyncSession = Depends(get_db)
) -> SupplierOut:
    supplier, ids = await service.create_supplier(db, payload)
    return _to_out(supplier, ids)


@router.get(
    "/{supplier_id}",
    response_model=SupplierOut,
    dependencies=[Depends(require_permission("reference.view"))],
)
async def get_supplier(supplier_id: UUID, db: AsyncSession = Depends(get_db)) -> SupplierOut:
    supplier, ids = await service.get_supplier_with_materials(db, supplier_id)
    return _to_out(supplier, ids)


@router.patch(
    "/{supplier_id}",
    response_model=SupplierOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def update_supplier(
    supplier_id: UUID, payload: SupplierUpdate, db: AsyncSession = Depends(get_db)
) -> SupplierOut:
    supplier = await service.update_supplier(db, supplier_id, payload)
    _, ids = await service.get_supplier_with_materials(db, supplier_id)
    return _to_out(supplier, ids)


@router.put(
    "/{supplier_id}/raw-materials",
    response_model=SupplierOut,
    dependencies=[Depends(require_permission("reference.update"))],
)
async def replace_raw_materials(
    supplier_id: UUID, raw_material_ids: list[UUID], db: AsyncSession = Depends(get_db)
) -> SupplierOut:
    supplier, ids = await service.replace_raw_materials(db, supplier_id, raw_material_ids)
    return _to_out(supplier, ids)


@router.delete(
    "/{supplier_id}",
    response_model=SupplierOut,
    dependencies=[Depends(require_permission("reference.archive"))],
)
async def archive_supplier(
    supplier_id: UUID, db: AsyncSession = Depends(get_db)
) -> SupplierOut:
    supplier = await service.archive_supplier(db, supplier_id)
    _, ids = await service.get_supplier_with_materials(db, supplier_id)
    return _to_out(supplier, ids)