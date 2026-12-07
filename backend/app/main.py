from fastapi import FastAPI

from app.api import (
    agents_api,
    auth,
    fssai,
    inventory,
    kds,
    orders,
    payments,
    tenants,
    webhooks,
)

app = FastAPI(
    title="CloudKitchen OS",
    version="1.2.0",
    description="Multi-tenant cloud kitchen platform: aggregator orders, KDS, inventory, "
    "Razorpay, GST and FSSAI.",
)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(tenants.router, prefix="/api/v1/tenants", tags=["Restaurant"])
app.include_router(webhooks.router, prefix="/api/webhooks", tags=["Webhooks"])
app.include_router(orders.router, prefix="/api/v1/orders", tags=["Orders"])
app.include_router(inventory.router, prefix="/api/v1/inventory", tags=["Inventory"])
app.include_router(kds.router, prefix="/api/v1/kds", tags=["KDS"])
app.include_router(payments.router, prefix="/api/v1/payments", tags=["Payments & GST"])
app.include_router(fssai.router, prefix="/api/v1/fssai", tags=["FSSAI & Compliance"])
app.include_router(agents_api.router, prefix="/api/v1/agents", tags=["Agents (mock)"])


@app.get("/")
def root():
    return {"service": "CloudKitchen OS", "version": app.version, "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok"}
