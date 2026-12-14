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


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="orders", lifespan=lifespan)


class OrderIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0, le=100)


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
    return order


@app.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    return order