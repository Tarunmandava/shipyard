import os
import random
import time
from contextlib import asynccontextmanager
from datetime import datetime
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from .db import Base, engine, get_db
from .models import Payment

# Chaos switches: set them to make this service slow or unreliable on purpose
FAIL_RATE = float(os.getenv("PAYMENTS_FAIL_RATE", "0"))
LATENCY_MS = int(os.getenv("PAYMENTS_LATENCY_MS", "0"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="payments", lifespan=lifespan)


class PaymentIn(BaseModel):
    order_id: int
    amount_eur: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    card_token: str = Field(min_length=1, max_length=40)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_id: int
    amount_eur: Decimal
    status: str
    created_at: datetime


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


@app.post("/payments", response_model=PaymentOut, status_code=201)
def create_payment(payload: PaymentIn, db: Session = Depends(get_db)):
    if LATENCY_MS > 0:
        time.sleep(LATENCY_MS / 1000)
    if random.random() < FAIL_RATE:
        raise HTTPException(status_code=500, detail="payment processor error")

    status = "declined" if payload.card_token == "tok_decline" else "approved"
    payment = Payment(
        order_id=payload.order_id, amount_eur=payload.amount_eur, status=status
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


@app.get("/payments/{payment_id}", response_model=PaymentOut)
def get_payment(payment_id: int, db: Session = Depends(get_db)):
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="payment not found")
    return payment