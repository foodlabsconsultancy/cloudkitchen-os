from tests.conftest import signup


def test_signup_login_and_me(client):
    signup(client)
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@spice-kitchen.example.com", "password": "correct-horse-battery"},
    )
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "owner"


def test_wrong_password_is_rejected(client):
    signup(client)
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@spice-kitchen.example.com", "password": "wrong-password!"},
    )
    assert r.status_code == 401


def test_duplicate_slug_is_rejected(client):
    signup(client)
    r = client.post(
        "/api/v1/auth/signup",
        json={
            "restaurant_name": "Other",
            "slug": "spice-kitchen",
            "email": "x@example.com",
            "password": "correct-horse-battery",
        },
    )
    assert r.status_code == 409


def test_endpoints_need_a_token(client):
    for path in ["/api/v1/orders/", "/api/v1/inventory/", "/api/v1/kds/", "/api/v1/fssai/batches"]:
        assert client.get(path).status_code == 401, path
    bad = {"Authorization": "Bearer not-a-token"}
    assert client.get("/api/v1/orders/", headers=bad).status_code == 401
