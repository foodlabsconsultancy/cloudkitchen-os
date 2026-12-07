
from fastapi import APIRouter
from .webhooks import orders_store

router = APIRouter()

@router.get("/")
def list_orders():
    return {"count": len(orders_store), "orders": orders_store[-20:][::-1]}

@router.get("/{order_id}")
def get_order(order_id: str):
    for o in orders_store:
        if o["order_id"]==order_id:
            return o
    return {"error":"not found"}
