import hashlib
import hmac
import json
from decimal import Decimal

from app.core.config import get_settings
from app.services import razorpay
from app.services.gst import split_inclusive
from tests.conftest import make_order

WEBHOOK_SECRET = "rzp-webhook-secret-123"


def test_gst_split_adds_up():
    s = split_inclusive(Decimal("525.00"), interstate=False)
    assert s.taxable_value == Decimal("500.00")
    assert s.cgst + s.sgst == Decimal("25.00")
    assert s.taxable_value + s.cgst + s.sgst == Decimal("525.00")
    odd = split_inclusive(Decimal("748.00"), interstate=False)
    assert odd.taxable_value + odd.cgst + odd.sgst == Decimal("748.00")
    inter = split_inclusive(Decimal("105.00"), interstate=True)
    assert (inter.igst, inter.cgst) == (Decimal("5.00"), Decimal("0.00"))


def test_invoice_is_saved_once_and_flags_aggregator(client, swiggy_ready):
    order = make_order(client, total=525)
    r = client.post(
        "/api/v1/payments/gst/invoice", json={"order_id": order["id"]}, headers=swiggy_ready
    )
    assert r.status_code == 201
    inv = r.json()
    assert inv["taxable_value"] == "500.00"
    assert inv["supplied_via_eco"] is True
    assert inv["irn"] is None
    again = client.post(
        "/api/v1/payments/gst/invoice", json={"order_id": order["id"]}, headers=swiggy_ready
    )
    assert again.json()["invoice_no"] == inv["invoice_no"]
    month = inv["created_at"][:7]
    summary = client.get(f"/api/v1/payments/gst/gstr1?month={month}", headers=swiggy_ready).json()
    assert summary["invoices"] == 1
    assert summary["eco_pays_gst_section_9_5"]["taxable_value"] == "500.00"


def test_create_order_without_keys_says_so(client, swiggy_ready):
    order = make_order(client)
    r = client.post(
        "/api/v1/payments/create-order", json={"order_id": order["id"]}, headers=swiggy_ready
    )
    assert r.status_code == 503


def _sign(body):
    raw = json.dumps(body).encode()
    return raw, hmac.new(WEBHOOK_SECRET.encode(), raw, hashlib.sha256).hexdigest()


def test_razorpay_flow(client, swiggy_ready, monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_key")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "rzp_test_secret")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET)
    get_settings.cache_clear()
    sent = {}

    def fake_create(amount_paise, receipt, notes):
        sent.update(amount=amount_paise, receipt=receipt)
        return {"id": "order_TEST123", "currency": "INR", "amount": amount_paise}

    monkeypatch.setattr(razorpay, "create_order", fake_create)
    order = make_order(client, total=525.5)
    r = client.post(
        "/api/v1/payments/create-order", json={"order_id": order["id"]}, headers=swiggy_ready
    )
    assert r.status_code == 201, r.text
    assert sent["amount"] == 52550  # paise, taken from the saved order

    event = {
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"id": "pay_1", "order_id": "order_TEST123"}}},
    }
    raw, sig = _sign(event)
    url = "/api/v1/payments/razorpay/webhook"
    assert client.post(url, content=raw).status_code == 401
    assert client.post(url, content=raw, headers={"X-Razorpay-Signature": "bad"}).status_code == 401
    r = client.post(url, content=raw, headers={"X-Razorpay-Signature": sig})
    assert r.json() == {"status": "ok", "payment_status": "captured"}
    paid = client.get(f"/api/v1/orders/{order['id']}", headers=swiggy_ready).json()
    assert paid["payment_status"] == "paid"

    # A late failure event must not undo a capture.
    failed = {
        "event": "payment.failed",
        "payload": {"payment": {"entity": {"id": "pay_2", "order_id": "order_TEST123"}}},
    }
    raw, sig = _sign(failed)
    client.post(url, content=raw, headers={"X-Razorpay-Signature": sig})
    again = client.get(f"/api/v1/orders/{order['id']}", headers=swiggy_ready).json()
    assert again["payment_status"] == "paid"


def test_razorpay_client_calls_orders_api(monkeypatch):
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_key")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "rzp_test_secret")
    get_settings.cache_clear()
    captured = {}

    class Resp:
        status_code = 200

        def json(self):
            return {"id": "order_X", "currency": "INR"}

    def fake_post(url, auth, json, timeout):
        captured.update(url=url, auth=auth, json=json)
        return Resp()

    monkeypatch.setattr(razorpay.httpx, "post", fake_post)
    out = razorpay.create_order(1000, "receipt-1", {"a": "b"})
    assert out["id"] == "order_X"
    assert captured["url"].endswith("/v1/orders")
    assert captured["auth"] == ("rzp_test_key", "rzp_test_secret")
    assert captured["json"]["amount"] == 1000


def test_agents_are_marked_mock(client, owner):
    r = client.get("/api/v1/agents/demand/forecast", headers=owner)
    assert r.json()["mock"] is True
