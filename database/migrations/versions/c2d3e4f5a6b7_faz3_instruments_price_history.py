"""faz3: instruments, stock_details, fund_details, price_history, raw_text_items

Revision ID: c2d3e4f5a6b7
Revises: b1a2c3d4e5f6
Create Date: 2026-07-07 00:00:00

"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c2d3e4f5a6b7"
down_revision: Union[str, None] = "b1a2c3d4e5f6"
branch_labels: Union[Sequence[str], None] = None
depends_on: Union[Sequence[str], None] = None


def upgrade() -> None:
    instrument_type_enum = sa.Enum("stock", "fund", "index", name="instrument_type")
    text_source_type_enum = sa.Enum("kap", "news", "social_media", name="text_source_type")

    op.create_table(
        "instruments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("symbol", sa.String(length=32), nullable=False, unique=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("instrument_type", instrument_type_enum, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("listed_at", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_instruments_symbol", "instruments", ["symbol"])
    op.create_index("ix_instruments_instrument_type", "instruments", ["instrument_type"])

    op.create_table(
        "stock_details",
        sa.Column(
            "instrument_id",
            sa.Uuid(),
            sa.ForeignKey("instruments.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("sector_name", sa.String(length=100), nullable=True),
        sa.Column("isin", sa.String(length=12), nullable=True),
    )

    op.create_table(
        "fund_details",
        sa.Column(
            "instrument_id",
            sa.Uuid(),
            sa.ForeignKey("instruments.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("fund_type", sa.String(length=100), nullable=True),
        sa.Column("management_company", sa.String(length=255), nullable=True),
    )

    op.create_table(
        "price_history",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "instrument_id",
            sa.Uuid(),
            sa.ForeignKey("instruments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("open", sa.Numeric(18, 4), nullable=False),
        sa.Column("high", sa.Numeric(18, 4), nullable=False),
        sa.Column("low", sa.Numeric(18, 4), nullable=False),
        sa.Column("close", sa.Numeric(18, 4), nullable=False),
        sa.Column("volume", sa.BigInteger(), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("instrument_id", "trade_date", name="uq_price_history_instrument_date"),
    )
    op.create_index("ix_price_history_instrument_id", "price_history", ["instrument_id"])
    op.create_index("ix_price_history_trade_date", "price_history", ["trade_date"])

    op.create_table(
        "raw_text_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "instrument_id",
            sa.Uuid(),
            sa.ForeignKey("instruments.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_type", text_source_type_enum, nullable=False),
        sa.Column("source_name", sa.String(length=100), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw_content", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=10), nullable=False, server_default="tr"),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_raw_text_items_instrument_id", "raw_text_items", ["instrument_id"])
    op.create_index("ix_raw_text_items_published_at", "raw_text_items", ["published_at"])
    op.create_index("ix_raw_text_items_source_type", "raw_text_items", ["source_type"])


def downgrade() -> None:
    op.drop_table("raw_text_items")
    op.drop_table("price_history")
    op.drop_table("fund_details")
    op.drop_table("stock_details")
    op.drop_index("ix_instruments_instrument_type", table_name="instruments")
    op.drop_index("ix_instruments_symbol", table_name="instruments")
    op.drop_table("instruments")
    sa.Enum(name="text_source_type").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="instrument_type").drop(op.get_bind(), checkfirst=True)
