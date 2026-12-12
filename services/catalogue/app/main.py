from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .db import Base, SessionLocal, engine, get_db
from .models import Product

SEED = [
    {"sku": "MUG-001", "name": "Shipyard mug", "price_eur": Decimal("12.00")},
    {"sku": "TEE-001", "name": "Shipyard t-shirt", "price_eur": Decimal("20.00")},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once at startup: create the table, add demo products if it's empty
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Product.id).limit(1)) is None:
            db.add_all([Product(**p) for p in SEED])
            db.commit()
    yield


app = FastAPI(title="catalogue", lifespan=lifespan)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    name: str
    price_eur: Decimal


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


@app.get("/products", response_model=list[ProductOut])
def list_products(db: Session = Depends(get_db)):
    return db.scalars(select(Product).order_by(Product.id)).all()


@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="product not found")
    return product