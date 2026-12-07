import pytest
from sqlalchemy import func, select

from app.db.models import Order
from app.db.session import bind_tenant, new_session
from tests.conftest import IS_POSTGRES, make_order, signup


def test_one_restaurant_cannot_see_another(client, swiggy_ready):
    order = make_order(client)
    other = signup(client, slug="other-kitchen")
    assert client.get("/api/v1/orders/", headers=other).json() == []
    assert client.get(f"/api/v1/orders/{order['id']}", headers=other).status_code == 404
    r = client.post(f"/api/v1/kds/{order['id']}/status", json={"status": "ready"}, headers=other)
    assert r.status_code == 404


@pytest.mark.skipif(not IS_POSTGRES, reason="row-level security needs PostgreSQL")
def test_database_hides_rows_without_tenant(client, swiggy_ready):
    order = make_order(client)
    other = signup(client, slug="other-kitchen")
    other_tid = client.get("/api/v1/auth/me", headers=other).json()["tenant_id"]
    with new_session() as db:
        # No tenant bound: the database itself returns nothing.
        assert db.scalar(select(func.count()).select_from(Order)) == 0
    with new_session() as db:
        import uuid

        bind_tenant(db, uuid.UUID(other_tid))
        # Even a query that forgets the tenant filter only sees its own rows.
        assert db.scalar(select(func.count()).select_from(Order)) == 0
        assert db.get(Order, uuid.UUID(order["id"])) is None
