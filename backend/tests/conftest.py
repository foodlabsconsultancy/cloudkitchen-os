"""Test setup.

By default tests run on SQLite. Set TEST_DATABASE_URL to a PostgreSQL URL (as a
non-superuser) to run them against real migrations and row-level security, as CI does.
"""

import hashlib
import hmac
import json
import os
import tempfile

import pytest

_sqlite_path = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_sqlite_path}")
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256"
os.environ["APP_ENV"] = "test"
for key in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET"):
    os.environ.pop(key, None)

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.session import get_engine, reset_engine  # noqa: E402
from app.main import app  # noqa: E402

IS_POSTGRES = os.environ["DATABASE_URL"].startswith("postgresql")


@pytest.fixture(scope="session", autouse=True)
def _schema():
    if IS_POSTGRES:
        from alembic.config import Config

        from alembic import command

        cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
        cfg.set_main_option(
            "script_location", os.path.join(os.path.dirname(__file__), "..", "alembic")
        )
        command.downgrade(cfg, "base")
        command.upgrade(cfg, "head")
    else:
        Base.metadata.create_all(get_engine())
    yield
    reset_engine()


@pytest.fixture(autouse=True)
def _clean_tables():
    yield
    engine = get_engine()
    names = [t.name for t in reversed(Base.metadata.sorted_tables)]
    with engine.begin() as conn:
        if IS_POSTGRES:
            # TRUNCATE is not subject to row-level security.
            conn.execute(text(f"TRUNCATE {', '.join(names)} CASCADE"))
        else:
            for name in names:
                conn.execute(text(f"DELETE FROM {name}"))


@pytest.fixture(autouse=True)
def _settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def signup(client, slug="spice-kitchen", email=None):
    r = client.post(
        "/api/v1/auth/signup",
        json={
            "restaurant_name": slug.replace("-", " ").title(),
            "slug": slug,
            "email": email or f"owner@{slug}.example.com",
            "password": "correct-horse-battery",
        },
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def owner(client):
    return signup(client)


SWIGGY_SECRET = "swiggy-secret-0123456789"


def sign(body: dict, secret: str) -> tuple[bytes, str]:
    raw = json.dumps(body).encode()
    return raw, hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()


def post_swiggy(client, slug, body, secret=SWIGGY_SECRET, signature=None):
    raw, sig = sign(body, secret)
    headers = {"Content-Type": "application/json"}
    if signature is not False:
        headers["X-Swiggy-Signature"] = signature or sig
    return client.post(f"/api/webhooks/{slug}/swiggy", content=raw, headers=headers)


@pytest.fixture
def swiggy_ready(client, owner):
    r = client.put(
        "/api/v1/tenants/me/integrations",
        json={"swiggy_webhook_secret": SWIGGY_SECRET},
        headers=owner,
    )
    assert r.status_code == 200, r.text
    return owner


def make_order(client, slug="spice-kitchen", order_id="SW-1001", total=525):
    body = {
        "order_id": order_id,
        "items": [{"name": "Biryani", "qty": 1}],
        "total": total,
        "customer_phone": "9876543210",
    }
    r = post_swiggy(client, slug, body)
    assert r.status_code == 200, r.text
    return r.json()["order"]
