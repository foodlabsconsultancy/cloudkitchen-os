"""Live events for kitchen screens, per tenant.

Single-process only: with more than one API pod, move fan-out to Redis pub/sub.
"""

from collections import defaultdict

import anyio
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, tenant_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[tenant_id].add(websocket)

    def disconnect(self, tenant_id: str, websocket: WebSocket) -> None:
        self._connections[tenant_id].discard(websocket)

    async def broadcast(self, tenant_id: str, message: dict) -> None:
        for websocket in list(self._connections[tenant_id]):
            try:
                await websocket.send_json(message)
            except Exception:  # client went away
                self.disconnect(tenant_id, websocket)


manager = ConnectionManager()


def publish(tenant_id, message: dict) -> None:
    """Send an event from synchronous (threadpool) code. No-op outside the event loop."""
    try:
        anyio.from_thread.run(manager.broadcast, str(tenant_id), message)
    except RuntimeError:
        pass
