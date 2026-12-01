from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.permissions import CurrentUser, require_permission
from app.modules.production import service
from app.modules.production.schemas import (
    BatchItemOut,
    BatchMaterialUsageOut,
    ProductionBatchCreate,
    ProductionBatchOut,
)

router = APIRouter(prefix="/production", tags=["production"])


def _to_out(batch, items, materials) -> ProductionBatchOut:
    return ProductionBatchOut(
        id=batch.id,
        batch_number=batch.batch_number,
        raw_material_id=batch.raw_material_id,
        input_weight_kg=batch.input_weight_kg,
        waste_weight_kg=batch.waste_weight_kg,
        total_output_weight_kg=batch.total_output_weight_kg,
        shortfall_kg=batch.shortfall_kg,
        shortfall_percent=batch.shortfall_percent,
        workers=batch.workers,
        work_duration_minutes=batch.work_duration_minutes,
        total_labor_cost=batch.total_labor_cost,
        labor_cost_per_unit=batch.labor_cost_per_unit,
        status=batch.status.value,
        occurred_at=batch.occurred_at,
        created_at=batch.created_at,
        items=[BatchItemOut.model_validate(i) for i in items],
        materials=[BatchMaterialUsageOut.model_validate(m) for m in materials],
    )


@router.post(
    "/batches",
    response_model=ProductionBatchOut,
    status_code=201,
    dependencies=[Depends(require_permission("production.create"))],
)
async def create_batch(
    payload: ProductionBatchCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
) -> ProductionBatchOut:
    from uuid import UUID as UUIDType

    user_uuid = UUIDType(user["user_id"])
    device_uuid = UUIDType(user["device_id"]) if user.get("device_id") else None
    batch = await service.create_batch(
        db, payload, user_id=user_uuid, device_id=device_uuid
    )
    items = await service.get_batch_items(db, batch.id)
    materials = await service.get_batch_materials(db, batch.id)
    return _to_out(batch, items, materials)


@router.get(
    "/batches",
    response_model=list[ProductionBatchOut],
    dependencies=[Depends(require_permission("production.view"))],
)
async def list_batches(db: AsyncSession = Depends(get_db)) -> list[ProductionBatchOut]:
    batches = await service.list_batches(db)
    out = []
    for b in batches:
        items = await service.get_batch_items(db, b.id)
        materials = await service.get_batch_materials(db, b.id)
        out.append(_to_out(b, items, materials))
    return out


@router.get(
    "/batches/{batch_id}",
    response_model=ProductionBatchOut,
    dependencies=[Depends(require_permission("production.view"))],
)
async def get_batch(batch_id: UUID, db: AsyncSession = Depends(get_db)) -> ProductionBatchOut:
    batch = await service.get_batch(db, batch_id)
    items = await service.get_batch_items(db, batch_id)
    materials = await service.get_batch_materials(db, batch_id)
    return _to_out(batch, items, materials)


@router.get(
    "/loss-benchmark",
    dependencies=[Depends(require_permission("production.view"))],
)
async def get_loss_benchmark(db: AsyncSession = Depends(get_db)) -> dict:
    return await service.get_loss_benchmark(db)