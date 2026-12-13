def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_readyz_when_database_is_up(client):
    r = client.get("/readyz")
    assert r.status_code == 200


def test_list_products_includes_seed_data(client):
    r = client.get("/products")
    assert r.status_code == 200
    skus = [p["sku"] for p in r.json()]
    assert "MUG-001" in skus


def test_get_one_product(client):
    r = client.get("/products/1")
    assert r.status_code == 200
    assert r.json()["sku"] == "MUG-001"


def test_unknown_product_is_404(client):
    r = client.get("/products/99999")
    assert r.status_code == 404


def test_non_number_id_is_rejected(client):
    r = client.get("/products/abc")
    assert r.status_code == 422