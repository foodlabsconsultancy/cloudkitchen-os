import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import OrderOut, OrderStatus
from app.db.models import Order
from app.db.session import get_db
from app.deps import CurrentUser, get_current_user

router = APIRouter()


def get_order_or_404(db: Session, tenant_id: uuid.UUID, order_id: uuid.UUID) -> Order:
    order = db.scalar(select(Order).where(Order.tenant_id == tenant_id, Order.id == order_id))
    if order is None:
        raise HTTPException(404, "Order not found")
    return order


@router.get("/", response_model=list[OrderOut])
def list_orders(
    status: OrderStatus | None = None,
    limit: int = Query(20, ge=1, le=200),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(Order).where(Order.tenant_id == user.tenant_id)
    if status:
        q = q.where(Order.status == status)
    return db.scalars(q.order_by(Order.created_at.desc(), Order.id).limit(limit)).all()


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_order_or_404(db, user.tenant_id, order_id)
