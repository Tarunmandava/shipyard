import httpx


def fake_catalogue(status=200, price="12.00"):
    def _get(url, timeout):
        return httpx.Response(
            status,
            json={"id": 1, "sku": "MUG-001", "name": "Shipyard mug", "price_eur": price},
        )
    return _get


def catalogue_down(url, timeout):
    raise httpx.ConnectError("connection refused")


def test_healthz(client):
    assert client.get("/healthz").status_code == 200


def test_create_order_calculates_total(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", fake_catalogue(price="12.00"))
    r = client.post("/orders", json={"product_id": 1, "quantity": 3})
    assert r.status_code == 201
    assert r.json()["unit_price_eur"] == "12.00"
    assert r.json()["total_eur"] == "36.00"


def test_unknown_product_is_422(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", fake_catalogue(status=404))
    r = client.post("/orders", json={"product_id": 999, "quantity": 1})
    assert r.status_code == 422
    assert r.json()["detail"] == "unknown product"


def test_catalogue_down_is_503(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", catalogue_down)
    r = client.post("/orders", json={"product_id": 1, "quantity": 1})
    assert r.status_code == 503
    assert r.json()["detail"] == "catalogue unavailable"


def test_quantity_must_be_positive(client):
    r = client.post("/orders", json={"product_id": 1, "quantity": 0})
    assert r.status_code == 422


def test_missing_order_is_404(client):
    assert client.get("/orders/999999").status_code == 404