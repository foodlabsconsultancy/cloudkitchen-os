import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

OrderStatus = Literal[
    "new", "accepted", "preparing", "ready", "dispatched", "delivered", "cancelled"
]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SignupIn(BaseModel):
    restaurant_name: str = Field(min_length=2, max_length=200)
    slug: str = Field(pattern=r"^[a-z0-9](?:[a-z0-9-]{1,61}[a-z0-9])$")
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeOut(BaseModel):
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    email: str
    role: str


class TenantOut(ORM):
    id: uuid.UUID
    name: str
    slug: str
    swiggy_webhook_configured: bool
    zomato_webhook_configured: bool


class IntegrationsIn(BaseModel):
    swiggy_webhook_secret: str | None = Field(default=None, min_length=16)
    zomato_webhook_secret: str | None = Field(default=None, min_length=16)


class OrderOut(ORM):
    id: uuid.UUID
    external_id: str
    channel: str
    items: list
    customer: dict
    total: Decimal
    payment_mode: str
    payment_status: str
    status: str
    created_at: datetime


class StatusIn(BaseModel):
    status: OrderStatus


class InventoryItemIn(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    name: str
    stock: Decimal = Field(ge=0)
    unit: str
    reorder_level: Decimal = Field(ge=0)
    cost_per_unit: Decimal = Field(ge=0)


class InventoryItemOut(ORM, InventoryItemIn):
    id: uuid.UUID


class Ingredient(BaseModel):
    sku: str
    qty: float = Field(gt=0)


class RecipeIn(BaseModel):
    dish: str
    ingredients: list[Ingredient] = Field(min_length=1)


class RecipeOut(ORM):
    id: uuid.UUID
    dish: str
    ingredients: list


class LicenseIn(BaseModel):
    license_no: str = Field(pattern=r"^\d{14}$")
    license_type: Literal["Registration", "State License", "Central License"]
    valid_until: date


class LicenseOut(ORM, LicenseIn):
    pass


class BatchIn(BaseModel):
    dish: str
    shelf_life_hours: int = Field(default=24, gt=0, le=24 * 30)
    temperature_c: float | None = None


class BatchOut(ORM):
    id: uuid.UUID
    batch_code: str
    dish: str
    manufactured_at: datetime
    expires_at: datetime
    traceability_hash: str
    temperature_log: list


class CreatePaymentIn(BaseModel):
    order_id: uuid.UUID


class InvoiceIn(BaseModel):
    order_id: uuid.UUID
    is_interstate: bool = False


class InvoiceOut(ORM):
    id: uuid.UUID
    order_id: uuid.UUID
    invoice_no: str
    hsn: str
    taxable_value: Decimal
    cgst: Decimal
    sgst: Decimal
    igst: Decimal
    total: Decimal
    supplied_via_eco: bool
    irn: str | None
    created_at: datetime
