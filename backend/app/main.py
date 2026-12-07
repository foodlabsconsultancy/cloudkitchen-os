
from fastapi import FastAPI
from app.api import webhooks, orders, inventory, kds, agents_api, payments, fssai
app = FastAPI(title="CloudKitchen OS", version="1.1.0", description="With Razorpay, GST, FSSAI, LangGraph Agents")
app.include_router(webhooks.router, prefix="/api/webhooks", tags=["Webhooks"])
app.include_router(orders.router, prefix="/api/v1/orders", tags=["Orders"])
app.include_router(inventory.router, prefix="/api/v1/inventory", tags=["Inventory"])
app.include_router(kds.router, prefix="/api/v1/kds", tags=["KDS"])
app.include_router(agents_api.router, prefix="/api/v1/agents", tags=["Agents"])
app.include_router(payments.router, prefix="/api/v1/payments", tags=["Payments & GST"])
app.include_router(fssai.router, prefix="/api/v1/fssai", tags=["FSSAI & Compliance"])
@app.get("/")
def root(): return {"service":"CloudKitchen OS v1.1","features":["razorpay","gst_e-invoice","fssai_batch","langgraph_agents"],"docs":"/docs"}
@app.get("/health")
def health(): return {"status":"ok"}
