import httpx


def fake_catalogue(status=200, price="12.00"):
    def _get(url, timeout):
        return httpx.Response(
            status,
            json={"id": 1, "sku": "MUG-001", "name": "Shipyard mug", "price_eur": price},
        )
    return _get


def fake_payments(status_code=201, payment_status="approved"):
    def _post(url, json, timeout):
        return httpx.Response(
            status_code,
            json={"id": 1, "order_id": json["order_id"], "status": payment_status},
        )
    return _post


def service_down(*args, **kwargs):
    raise httpx.ConnectError("connection refused")


ORDER = {"product_id": 1, "quantity": 3, "card_token": "tok_ok"}


def test_healthz(client):
    assert client.get("/healthz").status_code == 200


def test_paid_order(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", fake_catalogue(price="12.00"))
    monkeypatch.setattr("app.main.httpx.post", fake_payments())
    r = client.post("/orders", json=ORDER)
    assert r.status_code == 201
    assert r.json()["total_eur"] == "36.00"
    assert r.json()["status"] == "paid"


def test_declined_card_is_402(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", fake_catalogue())
    monkeypatch.setattr("app.main.httpx.post", fake_payments(payment_status="declined"))
    r = client.post("/orders", json=ORDER)
    assert r.status_code == 402


def test_payments_down_is_503(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", fake_catalogue())
    monkeypatch.setattr("app.main.httpx.post", service_down)
    r = client.post("/orders", json=ORDER)
    assert r.status_code == 503
    assert r.json()["detail"] == "payments unavailable"


def test_payments_error_is_503(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", fake_catalogue())
    monkeypatch.setattr("app.main.httpx.post", fake_payments(status_code=500))
    r = client.post("/orders", json=ORDER)
    assert r.status_code == 503


def test_unknown_product_is_422(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", fake_catalogue(status=404))
    r = client.post("/orders", json={**ORDER, "product_id": 999})
    assert r.status_code == 422


def test_catalogue_down_is_503(client, monkeypatch):
    monkeypatch.setattr("app.main.httpx.get", service_down)
    r = client.post("/orders", json=ORDER)
    assert r.json()["detail"] == "catalogue unavailable"


def test_quantity_must_be_positive(client):
    r = client.post("/orders", json={**ORDER, "quantity": 0})
    assert r.status_code == 422


def test_missing_order_is_404(client):
    assert client.get("/orders/999999").status_code == 404