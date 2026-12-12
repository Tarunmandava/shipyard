from fastapi import FastAPI, HTTPException

app = FastAPI(title="catalogue")

PRODUCTS = [
    {"id": 1, "sku": "MUG-001", "name": "Shipyard mug", "price_eur": 12.00},
    {"id":2, "sku": "TEE-001", "name": "Shipyard t-shirt", "price_eur": 20.00},
]

@app.get("/healthz")
def healthz():
    return {"status": "ok"}

@app.get("/products")
def list_products():
    return PRODUCTS

@app.get("/products/{product_id}")
def get_product(product_id: int):
    for p in PRODUCTS:
        if p["id"] == product_id:
            return p
    raise HTTPException(status_code=404, detail="product not found")