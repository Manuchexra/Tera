from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.packaging_materials.models import PackagingMaterial
from app.modules.products.models import Product, ProductMaterial
from app.modules.products.schemas import (
    ProductCreate,
    ProductMaterialIn,
    ProductUpdate,
)
from app.modules.raw_materials.models import RawMaterial


async def list_products(
    db: AsyncSession,
    *,
    search: str | None = None,
    raw_material_id: UUID | None = None,
    is_active: bool | None = None,
) -> list[Product]:
    stmt = select(Product).order_by(Product.name)
    if search:
        pattern = f"%{search.lower()}%"
        stmt = stmt.where(Product.name.ilike(pattern))
    if raw_material_id is not None:
        stmt = stmt.where(Product.raw_material_id == raw_material_id)
    if is_active is not None:
        stmt = stmt.where(Product.is_active == is_active)
    result = await db.scalars(stmt)
    return list(result)


async def get_product(db: AsyncSession, product_id: UUID) -> Product:
    product = await db.get(Product, product_id)
    if product is None:
        raise NotFoundError("Mahsulot topilmadi")
    return product


async def _validate_raw_material(db: AsyncSession, raw_material_id: UUID) -> RawMaterial:
    material = await db.get(RawMaterial, raw_material_id)
    if material is None:
        raise NotFoundError("Xom ashyo topilmadi")
    if not material.is_active:
        raise ConflictError("Xom ashyo arxivlangan")
    return material


async def _validate_packaging_material(db: AsyncSession, packaging_material_id: UUID) -> PackagingMaterial:
    material = await db.get(PackagingMaterial, packaging_material_id)
    if material is None:
        raise NotFoundError("Qadoq materiali topilmadi")
    if not material.is_active:
        raise ConflictError("Qadoq materiali arxivlangan")
    return material


def _build_materials(items: list[ProductMaterialIn]) -> list[ProductMaterial]:
    return [
        ProductMaterial(packaging_material_id=item.packaging_material_id, quantity=item.quantity)
        for item in items
    ]


async def create_product(db: AsyncSession, payload: ProductCreate) -> Product:
    await _validate_raw_material(db, payload.raw_material_id)

    exists = await db.scalar(
        select(Product).where(
            Product.raw_material_id == payload.raw_material_id,
            Product.weight_grams == payload.weight_grams,
        )
    )
    if exists is not None:
        raise ConflictError("Bu xom ashyo va og'irlikdagi mahsulot allaqachon mavjud")

    if payload.barcode:
        barcode_exists = await db.scalar(
            select(Product).where(Product.barcode == payload.barcode)
        )
        if barcode_exists is not None:
            raise ConflictError("Bu shtrix-kod allaqachon ishlatilgan")

    for item in payload.materials:
        await _validate_packaging_material(db, item.packaging_material_id)

    product = Product(
        name=payload.name,
        raw_material_id=payload.raw_material_id,
        weight_grams=payload.weight_grams,
        sale_price=payload.sale_price,
        barcode=payload.barcode,
        description=payload.description,
        materials=_build_materials(payload.materials),
    )
    db.add(product)
    await db.flush()
    await db.refresh(product)
    return product


async def update_product(db: AsyncSession, product_id: UUID, payload: ProductUpdate) -> Product:
    product = await get_product(db, product_id)
    data = payload.model_dump(exclude_unset=True)

    if "barcode" in data and data["barcode"] and data["barcode"] != product.barcode:
        barcode_exists = await db.scalar(
            select(Product).where(Product.barcode == data["barcode"], Product.id != product_id)
        )
        if barcode_exists is not None:
            raise ConflictError("Bu shtrix-kod allaqachon ishlatilgan")

    for key, value in data.items():
        setattr(product, key, value)
    await db.flush()
    await db.refresh(product)
    return product


async def replace_materials(
    db: AsyncSession, product_id: UUID, items: list[ProductMaterialIn]
) -> Product:
    product = await get_product(db, product_id)

    for item in items:
        await _validate_packaging_material(db, item.packaging_material_id)

    product.materials.clear()
    await db.flush()
    product.materials = _build_materials(items)
    await db.flush()
    await db.refresh(product)
    return product


async def archive_product(db: AsyncSession, product_id: UUID) -> Product:
    product = await get_product(db, product_id)
    product.is_active = False
    await db.flush()
    await db.refresh(product)
    return product