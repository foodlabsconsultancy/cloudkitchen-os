import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _id() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def _tenant() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), index=True)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


# --- Platform tables (no row-level security: needed to resolve the tenant) -------------


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[uuid.UUID] = _id()
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(63), unique=True)
    # TODO: encrypt at rest (KMS / pgcrypto) before production.
    swiggy_webhook_secret: Mapped[str | None] = mapped_column(String(200))
    zomato_webhook_secret: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = _created()


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = _tenant()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))  # owner | manager | staff
    created_at: Mapped[datetime] = _created()


class PaymentRoute(Base):
    """Maps a Razorpay order id to its tenant, so the shared webhook can find it."""

    __tablename__ = "payment_routes"
    razorpay_order_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[uuid.UUID] = _tenant()


# --- Tenant tables (row-level security on PostgreSQL) ----------------------------------


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("tenant_id", "channel", "external_id"),)
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = _tenant()
    external_id: Mapped[str] = mapped_column(String(100))
    channel: Mapped[str] = mapped_column(String(20))  # swiggy | zomato | d2c | pos
    items: Mapped[list] = mapped_column(JSON)
    customer: Mapped[dict] = mapped_column(JSON)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    payment_mode: Mapped[str] = mapped_column(String(20))
    payment_status: Mapped[str] = mapped_column(String(20), default="unpaid")
    status: Mapped[str] = mapped_column(String(20), default="new")
    raw_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = _created()


class InventoryItem(Base):
    __tablename__ = "inventory_items"
    __table_args__ = (UniqueConstraint("tenant_id", "sku"),)
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = _tenant()
    sku: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    stock: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    unit: Mapped[str] = mapped_column(String(16))
    reorder_level: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    cost_per_unit: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class Recipe(Base):
    __tablename__ = "recipes"
    __table_args__ = (UniqueConstraint("tenant_id", "dish"),)
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = _tenant()
    dish: Mapped[str] = mapped_column(String(200))
    ingredients: Mapped[list] = mapped_column(JSON)  # [{"sku": str, "qty": float}]


class FssaiLicense(Base):
    __tablename__ = "fssai_licenses"
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tenants.id", ondelete="CASCADE"), unique=True
    )
    license_no: Mapped[str] = mapped_column(String(14))
    license_type: Mapped[str] = mapped_column(String(40))
    valid_until: Mapped[date] = mapped_column(Date)


class FssaiBatch(Base):
    __tablename__ = "fssai_batches"
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = _tenant()
    batch_code: Mapped[str] = mapped_column(String(32))
    dish: Mapped[str] = mapped_column(String(200))
    manufactured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    traceability_hash: Mapped[str] = mapped_column(String(64))
    temperature_log: Mapped[list] = mapped_column(JSON)


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = _tenant()
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id"), index=True)
    razorpay_order_id: Mapped[str] = mapped_column(String(64), unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(64))
    amount_paise: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[str] = mapped_column(String(20), default="created")
    created_at: Mapped[datetime] = _created()


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (UniqueConstraint("tenant_id", "invoice_no"),)
    id: Mapped[uuid.UUID] = _id()
    tenant_id: Mapped[uuid.UUID] = _tenant()
    order_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("orders.id"), unique=True)
    invoice_no: Mapped[str] = mapped_column(String(32))
    hsn: Mapped[str] = mapped_column(String(8))
    taxable_value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cgst: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    sgst: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    igst: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    supplied_via_eco: Mapped[bool] = mapped_column(default=False)
    irn: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = _created()
