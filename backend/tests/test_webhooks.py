from tests.conftest import SWIGGY_SECRET, make_order, post_swiggy

BODY = {"order_id": "SW-1", "items": [{"name": "Biryani", "qty": 2}], "total": 900}


def test_missing_signature_is_rejected(client, swiggy_ready):
    r = post_swiggy(client, "spice-kitchen", BODY, signature=False)
    assert r.status_code == 401


def test_wrong_signature_is_rejected(client, swiggy_ready):
    r = post_swiggy(client, "spice-kitchen", BODY, secret="some-other-secret-123")
    assert r.status_code == 401


def test_no_secret_configured_is_rejected(client, owner):
    r = post_swiggy(client, "spice-kitchen", BODY)
    assert r.status_code == 409


def test_unknown_restaurant(client, swiggy_ready):
    assert post_swiggy(client, "nobody", BODY).status_code == 404


def test_valid_order_is_saved_once(client, swiggy_ready):
    r = post_swiggy(client, "spice-kitchen", BODY)
    assert r.status_code == 200
    assert r.json()["status"] == "accepted"
    again = post_swiggy(client, "spice-kitchen", BODY)
    assert again.json()["status"] == "duplicate"
    orders = client.get("/api/v1/orders/", headers=swiggy_ready).json()
    assert len(orders) == 1
    assert orders[0]["total"] == "900.00"


def test_phone_is_masked(client, swiggy_ready):
    order = make_order(client)
    assert order["customer"]["phone"] == "******3210"


def test_missing_fields_are_rejected(client, swiggy_ready):
    r = post_swiggy(client, "spice-kitchen", {"order_id": "SW-2"})
    assert r.status_code == 422


def test_mock_endpoint_needs_login(client, owner):
    assert client.post("/api/webhooks/mock", json=BODY).status_code == 401
    r = client.post("/api/webhooks/mock", json=BODY, headers=owner)
    assert r.status_code == 201


def test_secret_must_be_long(client, owner):
    r = client.put(
        "/api/v1/tenants/me/integrations", json={"swiggy_webhook_secret": "short"}, headers=owner
    )
    assert r.status_code == 422
    assert SWIGGY_SECRET  # used by fixtures
