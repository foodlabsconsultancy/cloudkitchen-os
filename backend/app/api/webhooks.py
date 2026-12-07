"""Aggregator order webhooks (Swiggy, Zomato).

Each restaurant gets its own URL: POST /api/webhooks/{tenant_slug}/{channel}.
Every call must carry a valid HMAC-SHA256 signature of the raw body, made with
the secret the restaurant saved under /api/v1/tenants/me/integrations.
NOTE: payload field names are our best guess until we have the partners' API docs.
"""

import hashlib
import hmac
import json
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.schemas import OrderOut
from app.core.config import get_settings
from app.db.models import Order, Tenant
from app.db.session import bind_tenant, get_db, new_session
from app.deps import CurrentUser, require_roles
from app.services.realtime import publish

router = APIRouter()


def verify_signature(raw: bytes, signature: str | None, secret: str | None) -> None:
    if not secret:
        raise HTTPException(status.HTTP_409_CONFLICT, "Webhook secret not configured")
    if not signature:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing signature")
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid signature")


def _mask_phone(phone: str | None) -> str | None:
    digits = "".join(c for c in str(phone or "") if c.isdigit())
    return f"******{digits[-4:]}" if len(digits) >= 4 else None


def _money(value) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise HTTPException(422, "total is not a number") from None
    if amount <= 0:
        raise HTTPException(422, "total must be positive")
    return amount


def _require(payload: dict, *keys: str) -> None:
    missing = [k for k in keys if not payload.get(k)]
    if missing:
        raise HTTPException(422, f"Missing fields: {', '.join(missing)}")


def adapt_swiggy(p: dict) -> dict:
    _require(p, "order_id", "items", "total")
    return {
        "external_id": str(p["order_id"]),
        "items": p["items"],
        "customer": {"id": p.get("customer_id"), "phone": _mask_phone(p.get("customer_phone"))},
        "total": _money(p["total"]),
        "payment_mode": p.get("payment", "online"),
    }


def adapt_zomato(p: dict) -> dict:
    _require(p, "orderId", "orderItems", "totalAmount")
    return {
        "external_id": str(p["orderId"]),
        "items": p["orderItems"],
        "customer": {"id": p.get("userId"), "phone": _mask_phone(p.get("userPhone"))},
        "total": _money(p["totalAmount"]),
        "payment_mode": p.get("paymentMode", "online"),
    }


ADAPTERS = {"swiggy": adapt_swiggy, "zomato": adapt_zomato}


def save_order(
    db: Session, tenant_id, channel: str, fields: dict, raw: bytes
) -> tuple[Order, bool]:
    """Insert the order once; a repeated delivery of the same order returns the first copy."""
    existing = db.scalar(
        select(Order).where(
            Order.tenant_id == tenant_id,
            Order.channel == channel,
            Order.external_id == fields["external_id"],
        )
    )
    if existing:
        return existing, False
    order = Order(
        tenant_id=tenant_id,
        channel=channel,
        raw_hash=hashlib.sha256(raw).hexdigest(),
        status="new",
        payment_status="unpaid",
        **fields,
    )
    db.add(order)
    db.commit()
    return order, True


def _ingest(tenant_slug: str, channel: str, raw: bytes, signature: str | None) -> dict:
    with new_session() as db:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == tenant_slug))
        if tenant is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown restaurant")
        secret = (
            tenant.swiggy_webhook_secret if channel == "swiggy" else tenant.zomato_webhook_secret
        )
        verify_signature(raw, signature, secret)
        try:
            payload = json.loads(raw)
        except ValueError:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Body is not valid JSON") from None
        if not isinstance(payload, dict):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Body must be a JSON object")
        fields = ADAPTERS[channel](payload)
        bind_tenant(db, tenant.id)
        order, created = save_order(db, tenant.id, channel, fields, raw)
        out = OrderOut.model_validate(order).model_dump(mode="json")
    if created:
        publish(tenant.id, {"type": "order.created", "order": out})
    return {"status": "accepted" if created else "duplicate", "order": out}


@router.post("/{tenant_slug}/swiggy")
async def swiggy_webhook(
    tenant_slug: str, request: Request, x_swiggy_signature: str | None = Header(None)
):
    raw = await request.body()
    return await run_in_threadpool(_ingest, tenant_slug, "swiggy", raw, x_swiggy_signature)


@router.post("/{tenant_slug}/zomato")
async def zomato_webhook(
    tenant_slug: str, request: Request, x_zomato_signature: str | None = Header(None)
):
    raw = await request.body()
    return await run_in_threadpool(_ingest, tenant_slug, "zomato", raw, x_zomato_signature)


@router.post("/mock", status_code=status.HTTP_201_CREATED)
def mock_order(
    payload: dict,
    user: CurrentUser = Depends(require_roles("owner", "manager")),
    db: Session = Depends(get_db),
):
    """Create a test order without an aggregator. Disabled in production."""
    if get_settings().app_env == "prod":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not available in production")
    channel = payload.get("channel", "swiggy")
    if channel not in ADAPTERS:
        raise HTTPException(422, "channel must be swiggy or zomato")
    fields = ADAPTERS[channel](payload)
    raw = json.dumps(payload, sort_keys=True, default=str).encode()
    order, created = save_order(db, user.tenant_id, channel, fields, raw)
    out = OrderOut.model_validate(order).model_dump(mode="json")
    if created:
        publish(user.tenant_id, {"type": "order.created", "order": out})
    return {"status": "accepted" if created else "duplicate", "order": out}
