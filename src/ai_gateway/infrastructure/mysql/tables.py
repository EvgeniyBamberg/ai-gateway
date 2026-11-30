"""Schema. SQLAlchemy Core, not ORM: queries stay explicit and easy to EXPLAIN.

The order keeps a full tariff snapshot: the price is locked at purchase time,
a later catalog price change must not touch orders already sold.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    CHAR,
    DECIMAL,
    JSON,
    BigInteger,
    Column,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import DATETIME

metadata = MetaData()

MONEY: DECIMAL[Decimal] = DECIMAL(12, 6)

orders = Table(
    "orders",
    metadata,
    Column("id", CHAR(36), primary_key=True),
    Column("customer", String(100), nullable=False),
    Column("tariff_code", String(40), nullable=False),
    Column("prompt", Text, nullable=False),
    Column("tariff", JSON, nullable=False),
    Column("price", MONEY, nullable=False),
    Column("spending_cap", MONEY, nullable=False),
    Column("status", String(16), nullable=False),
    Column("created_at", DATETIME(fsp=6), nullable=False, server_default=func.now(6)),
    Column(
        "updated_at",
        DATETIME(fsp=6),
        nullable=False,
        server_default=func.now(6),
        onupdate=func.now(6),
    ),
    Index("ix_orders_customer_created", "customer", "created_at"),
    mysql_engine="InnoDB",
)

attempts = Table(
    "attempts",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("order_id", CHAR(36), ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
    Column("seq", Integer, nullable=False),
    Column("variant_id", String(160), nullable=False),
    Column("cost", MONEY, nullable=False),
    Column("status", String(16), nullable=False),
    Column("video_url", String(500), nullable=True),
    Column("note", String(500), nullable=True),
    Column("created_at", DATETIME(fsp=6), nullable=False, server_default=func.now(6)),
    UniqueConstraint("order_id", "seq", name="uq_attempts_order_seq"),
    mysql_engine="InnoDB",
)
