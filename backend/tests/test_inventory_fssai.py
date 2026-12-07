from datetime import date, timedelta


def test_inventory_recipe_and_consume(client, owner):
    for item in [
        {
            "sku": "CHK",
            "name": "Chicken",
            "stock": 1,
            "unit": "kg",
            "reorder_level": 0.5,
            "cost_per_unit": 220,
        },
        {
            "sku": "RICE",
            "name": "Rice",
            "stock": 5,
            "unit": "kg",
            "reorder_level": 2,
            "cost_per_unit": 95,
        },
    ]:
        assert client.put("/api/v1/inventory/items", json=item, headers=owner).status_code == 200
    recipe = {
        "dish": "Biryani",
        "ingredients": [{"sku": "CHK", "qty": 0.25}, {"sku": "RICE", "qty": 0.2}],
    }
    assert client.put("/api/v1/inventory/recipes", json=recipe, headers=owner).status_code == 200

    r = client.post("/api/v1/inventory/consume", json={"dish": "Biryani", "qty": 3}, headers=owner)
    assert r.status_code == 200
    stock = {
        i["sku"]: float(i["stock"]) for i in client.get("/api/v1/inventory/", headers=owner).json()
    }
    assert stock == {"CHK": 0.25, "RICE": 4.4}
    low = client.get("/api/v1/inventory/low-stock", headers=owner).json()
    assert [i["sku"] for i in low] == ["CHK"]

    r = client.post("/api/v1/inventory/consume", json={"dish": "Biryani", "qty": 2}, headers=owner)
    assert r.status_code == 409  # not enough chicken; nothing deducted
    stock = {
        i["sku"]: float(i["stock"]) for i in client.get("/api/v1/inventory/", headers=owner).json()
    }
    assert stock["RICE"] == 4.4


def test_fssai_license_batches_and_compliance(client, owner):
    check = client.get("/api/v1/fssai/compliance-check", headers=owner).json()
    assert check["license_on_file"] is False
    lic = {
        "license_no": "12345678901234",
        "license_type": "State License",
        "valid_until": str(date.today() + timedelta(days=30)),
    }
    assert client.put("/api/v1/fssai/license", json=lic, headers=owner).status_code == 200
    r = client.post(
        "/api/v1/fssai/batch", json={"dish": "Biryani", "temperature_c": 4}, headers=owner
    )
    assert r.status_code == 201
    check = client.get("/api/v1/fssai/compliance-check", headers=owner).json()
    assert check["license_valid"] is True
    assert check["renewal_due_soon"] is True
    assert check["batches_logged_last_24h"] == 1


def test_bad_license_number(client, owner):
    lic = {"license_no": "123", "license_type": "State License", "valid_until": "2027-01-01"}
    assert client.put("/api/v1/fssai/license", json=lic, headers=owner).status_code == 422
