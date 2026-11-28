"""add product weight options and order snapshots

Revision ID: d6e1a8b2c4f7
Revises: b8c9d0e1f2a3
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d6e1a8b2c4f7"
down_revision: Union[str, None] = "b8c9d0e1f2a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column(
            "selling_mode",
            sa.String(length=10),
            nullable=False,
            server_default="piece",
        ),
    )
    op.create_check_constraint(
        "ck_products_selling_mode",
        "products",
        "selling_mode IN ('piece', 'weight')",
    )

    op.create_table(
        "product_weight_options",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("grams", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE"),
        sa.CheckConstraint("grams > 0", name="ck_product_weight_options_grams"),
        sa.CheckConstraint("price >= 0", name="ck_product_weight_options_price"),
    )
    op.create_index(
        "ix_product_weight_options_product_id",
        "product_weight_options",
        ["product_id"],
    )
    op.create_index(
        "ix_product_weight_options_product_active",
        "product_weight_options",
        ["product_id", "is_active", "sort_order"],
    )

    op.add_column("order_items", sa.Column("weight_option_id", sa.Integer(), nullable=True))
    op.add_column("order_items", sa.Column("weight_option_name_snapshot", sa.String(length=120), nullable=True))
    op.add_column("order_items", sa.Column("weight_grams_snapshot", sa.Integer(), nullable=True))
    op.add_column("order_items", sa.Column("weight_unit_price_snapshot", sa.Numeric(10, 2), nullable=True))
    op.add_column("order_items", sa.Column("weight_ordered_quantity_snapshot", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_order_items_weight_option_id",
        "order_items",
        "product_weight_options",
        ["weight_option_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_order_items_weight_option_id",
        "order_items",
        ["weight_option_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_order_items_weight_option_id", table_name="order_items")
    op.drop_constraint("fk_order_items_weight_option_id", "order_items", type="foreignkey")
    op.drop_column("order_items", "weight_ordered_quantity_snapshot")
    op.drop_column("order_items", "weight_unit_price_snapshot")
    op.drop_column("order_items", "weight_grams_snapshot")
    op.drop_column("order_items", "weight_option_name_snapshot")
    op.drop_column("order_items", "weight_option_id")

    op.drop_index("ix_product_weight_options_product_active", table_name="product_weight_options")
    op.drop_index("ix_product_weight_options_product_id", table_name="product_weight_options")
    op.drop_table("product_weight_options")

    op.drop_constraint("ck_products_selling_mode", "products", type="check")
    op.drop_column("products", "selling_mode")
