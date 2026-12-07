import uuid

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from fastapi import HTTPException as HTTPError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.orders import get_order_or_404
from app.api.schemas import OrderOut, StatusIn
from app.db.models import Order
from app.db.session import get_db, new_session
from app.deps import CurrentUser, get_current_user, user_from_token
from app.services.realtime import manager, publish

router = APIRouter()

ACTIVE = ("new", "accepted", "preparing")


@router.get("/", response_model=list[OrderOut])
def kitchen_queue(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Orders the kitchen still has to cook, oldest first."""
    q = (
        select(Order)
        .where(Order.tenant_id == user.tenant_id, Order.status.in_(ACTIVE))
        .order_by(Order.created_at, Order.id)
        .limit(100)
    )
    return db.scalars(q).all()


@router.post("/{order_id}/status", response_model=OrderOut)
def update_status(
    order_id: uuid.UUID,
    body: StatusIn,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = get_order_or_404(db, user.tenant_id, order_id)
    order.status = body.status
    db.commit()
    out = OrderOut.model_validate(order)
    publish(user.tenant_id, {"type": "order.status", "order": out.model_dump(mode="json")})
    return out


@router.websocket("/ws")
async def kds_ws(websocket: WebSocket, token: str = Query(...)):
    """Live kitchen feed. Connect with ?token=<access token>."""
    with new_session() as db:
        try:
            user = user_from_token(token, db)
        except HTTPError:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    tenant_id = str(user.tenant_id)
    await manager.connect(tenant_id, websocket)
    try:
        while True:
            await websocket.receive_text()  # keep the socket open; clients may send pings
    except WebSocketDisconnect:
        manager.disconnect(tenant_id, websocket)
