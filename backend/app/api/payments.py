import json
import re
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.orders import get_order_or_404
from app.api.schemas import CreatePaymentIn, InvoiceIn, InvoiceOut
from app.core.config import get_settings
from app.db.models import Invoice, Order, Payment, PaymentRoute
from app.db.session import bind_tenant, get_db, new_session
from app.deps import CurrentUser, get_current_user, require_roles
from app.services import razorpay
from app.services.gst import ECO_CHANNELS, HSN_RESTAURANT, split_inclusive

router = APIRouter()


@router.post("/create-order", status_code=status.HTTP_201_CREATED)
def create_payment_order(
    body: CreatePaymentIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a Razorpay order for one of our orders. The amount always comes from the database."""
    order = get_order_or_404(db, user.tenant_id, body.order_id)
    if order.payment_status == "paid":
        raise HTTPException(409, "Order is already paid")
    amount_paise = int((order.total * 100).to_integral_value())
    try:
        rzp = razorpay.create_order(
            amount_paise,
            receipt=str(order.id),
            notes={"tenant_id": str(user.tenant_id), "order_id": str(order.id)},
        )
    except razorpay.RazorpayNotConfigured as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from None
    except razorpay.RazorpayError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e)) from None
    db.add(PaymentRoute(razorpay_order_id=rzp["id"], tenant_id=user.tenant_id))
    db.add(
        Payment(
            tenant_id=user.tenant_id,
            order_id=order.id,
            razorpay_order_id=rzp["id"],
            amount_paise=amount_paise,
            currency=rzp.get("currency", "INR"),
            status="created",
        )
    )
    db.commit()
    return {
        "razorpay_order_id": rzp["id"],
        "amount": amount_paise,
        "currency": rzp.get("currency", "INR"),
        "key_id": get_settings().razorpay_key_id,  # public key for Razorpay Checkout
    }


PAYMENT_EVENTS = {"payment.captured": "captured", "payment.failed": "failed"}


def _handle_razorpay_event(raw: bytes, signature: str | None) -> dict:
    try:
        razorpay.verify_webhook(raw, signature)
    except razorpay.RazorpayNotConfigured as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from None
    except PermissionError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(e)) from None
    try:
        event = json.loads(raw)
        new_status = PAYMENT_EVENTS.get(event.get("event"))
        entity = event["payload"]["payment"]["entity"] if new_status else None
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unexpected webhook body") from None
    if not new_status:
        return {"status": "ignored", "event": event.get("event")}
    with new_session() as db:
        route = db.get(PaymentRoute, entity.get("order_id"))
        if route is None:
            return {"status": "ignored", "reason": "unknown order"}
        bind_tenant(db, route.tenant_id)
        payment = db.scalar(
            select(Payment).where(
                Payment.tenant_id == route.tenant_id,
                Payment.razorpay_order_id == route.razorpay_order_id,
            )
        )
        if payment is None:
            return {"status": "ignored", "reason": "unknown order"}
        if payment.status != "captured":  # never downgrade a captured payment
            payment.status = new_status
            payment.razorpay_payment_id = entity.get("id")
            order = db.get(Order, payment.order_id)
            order.payment_status = "paid" if new_status == "captured" else "failed"
        db.commit()
        return {"status": "ok", "payment_status": payment.status}


@router.post("/razorpay/webhook")
async def razorpay_webhook(request: Request, x_razorpay_signature: str | None = Header(None)):
    raw = await request.body()
    return await run_in_threadpool(_handle_razorpay_event, raw, x_razorpay_signature)


@router.post("/gst/invoice", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def create_invoice(
    body: InvoiceIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Tax invoice for an order (B2C). Calling it again returns the same invoice.

    No IRN: e-invoicing (IRN/QR from the IRP) applies to B2B supplies, not these B2C bills.
    """
    order = get_order_or_404(db, user.tenant_id, body.order_id)
    existing = db.scalar(
        select(Invoice).where(Invoice.tenant_id == user.tenant_id, Invoice.order_id == order.id)
    )
    if existing:
        return existing
    split = split_inclusive(order.total, body.is_interstate)
    prefix = f"CK-{datetime.now(UTC):%Y%m}-"
    count = db.scalar(
        select(func.count())
        .select_from(Invoice)
        .where(Invoice.tenant_id == user.tenant_id, Invoice.invoice_no.like(f"{prefix}%"))
    )
    invoice = Invoice(
        tenant_id=user.tenant_id,
        order_id=order.id,
        invoice_no=f"{prefix}{count + 1:05d}",
        hsn=HSN_RESTAURANT,
        taxable_value=split.taxable_value,
        cgst=split.cgst,
        sgst=split.sgst,
        igst=split.igst,
        total=split.total,
        supplied_via_eco=order.channel in ECO_CHANNELS,
        irn=None,
    )
    db.add(invoice)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Invoice number clash, please retry") from None
    return invoice


@router.get("/gst/gstr1")
def gstr1_summary(
    month: str,
    user: CurrentUser = Depends(require_roles("owner", "manager")),
    db: Session = Depends(get_db),
):
    """Monthly B2C totals from saved invoices, split by who pays the GST."""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(422, "month must look like 2026-12")
    prefix = f"CK-{month.replace('-', '')}-"
    rows = db.scalars(
        select(Invoice).where(
            Invoice.tenant_id == user.tenant_id, Invoice.invoice_no.like(f"{prefix}%")
        )
    ).all()

    def total(items, field):
        return str(sum((getattr(i, field) for i in items), Decimal("0.00")))

    fields = ("taxable_value", "cgst", "sgst", "igst")
    own = [i for i in rows if not i.supplied_via_eco]
    eco = [i for i in rows if i.supplied_via_eco]
    return {
        "month": month,
        "invoices": len(rows),
        "restaurant_pays_gst": {f: total(own, f) for f in fields},
        "eco_pays_gst_section_9_5": {f: total(eco, f) for f in fields},
    }
