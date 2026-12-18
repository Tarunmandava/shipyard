PAYMENT = {"order_id": 1, "amount_eur": "36.00", "card_token": "tok_ok"}


def test_healthz(client):
    assert client.get("/healthz").status_code == 200


def test_approved_payment(client):
    r = client.post("/payments", json=PAYMENT)
    assert r.status_code == 201
    assert r.json()["status"] == "approved"
        assert r.json()["amount_eur"] == "99.00"

def test_declined_card(client):
    r = client.post("/payments", json={**PAYMENT, "card_token": "tok_decline"})
    assert r.status_code == 201
    assert r.json()["status"] == "declined"


def test_amount_must_be_positive(client):
    r = client.post("/payments", json={**PAYMENT, "amount_eur": "0"})
    assert r.status_code == 422


def test_chaos_fail_rate_returns_500(client, monkeypatch):
    monkeypatch.setattr("app.main.FAIL_RATE", 1.0)
    r = client.post("/payments", json=PAYMENT)
    assert r.status_code == 500


def test_missing_payment_is_404(client):
    assert client.get("/payments/999999").status_code == 404
    