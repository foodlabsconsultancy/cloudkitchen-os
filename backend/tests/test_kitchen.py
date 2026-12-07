from tests.conftest import make_order


def test_queue_and_status(client, swiggy_ready):
    order = make_order(client)
    queue = client.get("/api/v1/kds/", headers=swiggy_ready).json()
    assert [o["id"] for o in queue] == [order["id"]]
    r = client.post(
        f"/api/v1/kds/{order['id']}/status", json={"status": "ready"}, headers=swiggy_ready
    )
    assert r.status_code == 200
    assert client.get("/api/v1/kds/", headers=swiggy_ready).json() == []


def test_invalid_status_rejected(client, swiggy_ready):
    order = make_order(client)
    r = client.post(
        f"/api/v1/kds/{order['id']}/status", json={"status": "eaten"}, headers=swiggy_ready
    )
    assert r.status_code == 422


def test_websocket_receives_new_orders(client, swiggy_ready):
    token = swiggy_ready["Authorization"].split()[1]
    with client.websocket_connect(f"/api/v1/kds/ws?token={token}") as ws:
        make_order(client, order_id="SW-WS")
        event = ws.receive_json()
        assert event["type"] == "order.created"
        assert event["order"]["external_id"] == "SW-WS"


def test_websocket_rejects_bad_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/kds/ws?token=nope") as ws:
            ws.receive_json()
