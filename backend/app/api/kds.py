
from fastapi import APIRouter, WebSocket
import asyncio
router = APIRouter()
connected = []

@router.websocket("/ws")
async def kds_ws(websocket: WebSocket):
    await websocket.accept()
    connected.append(websocket)
    try:
        while True:
            await asyncio.sleep(10)
            await websocket.send_json({"type":"ping","msg":"KDS alive"})
    except:
        connected.remove(websocket)

@router.get("/")
def kds_orders():
    from .webhooks import orders_store
    # Only new/preparing
    return [o for o in orders_store if o["status"] in ["new","preparing"]][-20:]

@router.post("/{order_id}/status")
def update_status(order_id: str, status: str):
    from .webhooks import orders_store
    for o in orders_store:
        if o["order_id"]==order_id:
            o["status"]=status
            return o
    return {"error":"not found"}
