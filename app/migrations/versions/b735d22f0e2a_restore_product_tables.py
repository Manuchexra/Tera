"""restore product tables removed by the supplier migration

Revision ID: b735d22f0e2a
Revises: 92eaafc06265
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b735d22f0e2a"
down_revision: Union[str, Sequence[str], None] = "92eaafc06265"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("products"):
        op.create_table(
            "products",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("name", sa.String(length=200), nullable=False),
            sa.Column("raw_material_id", sa.UUID(), nullable=False),
            sa.Column("weight_grams", sa.Integer(), nullable=False),
            sa.Column("sale_price", sa.Numeric(precision=14, scale=2), nullable=False),
            sa.Column("barcode", sa.String(length=100), nullable=True),
            sa.Column("description", sa.String(length=1000), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(
                ["raw_material_id"], ["raw_materials.id"], ondelete="RESTRICT"
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "raw_material_id", "weight_grams", name="uq_product_material_weight"
            ),
        )
        op.create_index("ix_products_name", "products", ["name"], unique=False)
        op.create_index(
            "ix_products_raw_material_id", "products", ["raw_material_id"], unique=False
        )
        op.create_index("ix_products_barcode", "products", ["barcode"], unique=False)
        op.create_index("ix_products_is_active", "products", ["is_active"], unique=False)

    if not inspector.has_table("product_materials"):
        op.create_table(
            "product_materials",
            sa.Column("id", sa.UUID(), nullable=False),
            sa.Column("product_id", sa.UUID(), nullable=False),
            sa.Column("packaging_material_id", sa.UUID(), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.ForeignKeyConstraint(
                ["product_id"], ["products.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["packaging_material_id"],
                ["packaging_materials.id"],
                ondelete="RESTRICT",
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint(
                "product_id", "packaging_material_id", name="uq_product_packaging"
            ),
        )
        op.create_index(
            "ix_product_materials_product_id",
            "product_materials",
            ["product_id"],
            unique=False,
        )
        op.create_index(
            "ix_product_materials_packaging_material_id",
            "product_materials",
            ["packaging_material_id"],
            unique=False,
        )


def downgrade() -> None:
    pass
