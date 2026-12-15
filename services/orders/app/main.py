import os
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal

import httpx
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import Base, engine, get_db
from .models import Order

CATALOGUE_URL = os.getenv("CATALOGUE_URL", "http://localhost:8001")
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://localhost:8003")

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="orders", lifespan=lifespan)


class OrderIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=100)
    card_token: str = Field(min_length=1, max_length=40)

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int
    quantity: int
    unit_price_eur: Decimal
    total_eur: Decimal
    status: str
    created_at: datetime


def fetch_product(product_id: int) -> dict:
    try:
        r = httpx.get(f"{CATALOGUE_URL}/products/{product_id}", timeout=2.0)
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="catalogue unavailable")
    if r.status_code == 404:
        raise HTTPException(status_code=422, detail="unknown product")
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail="catalogue error")
    return r.json()

def charge(order: Order, card_token: str) -> str:
    try:
        r = httpx.post(
            f"{PAYMENTS_URL}/payments",
            json={
                "order_id": order.id,
                "amount_eur": str(order.total_eur),
                "card_token": card_token,
            },
            timeout=2.0,
        )
    except httpx.RequestError as exc:
        print(f"payments call failed: {exc!r}")
        return "payment_failed"
    if r.status_code != 201:
        print(f"payments returned {r.status_code}: {r.text}")
        return "payment_failed"
    return "paid" if r.json()["status"] == "approved" else "payment_declined"

@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/readyz")
def readyz(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable")
    return {"status": "ready"}


@app.post("/orders", response_model=OrderOut, status_code=201)
def create_order(payload: OrderIn, db: Session = Depends(get_db)):
    product = fetch_product(payload.product_id)
    unit_price = Decimal(product["price_eur"])
    order = Order(
        product_id=payload.product_id,
        quantity=payload.quantity,
        unit_price_eur=unit_price,
        total_eur=unit_price * payload.quantity,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    order.status = charge(order, payload.card_token)
    db.commit()
    db.refresh(order)

    if order.status == "payment_declined":
        raise HTTPException(status_code=402, detail="card declined")
    if order.status == "payment_failed":
        raise HTTPException(status_code=503, detail="payments unavailable")
    return order