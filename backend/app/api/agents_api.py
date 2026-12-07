"""AI agent endpoints. PLACEHOLDERS: they return fixed sample answers, marked mock=true.

The LangGraph design lives in app/agents/. Wire these to real models in Phase 3.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.deps import CurrentUser, get_current_user

router = APIRouter()

MOCK_NOTE = "Sample answer. No model is called yet."


@router.get("/order-intelligence/predict")
def predict(items: str = "Biryani", user: CurrentUser = Depends(get_current_user)):
    base = {"Biryani": 18, "Paneer Tikka": 12, "Butter Chicken": 15}
    return {
        "mock": True,
        "note": MOCK_NOTE,
        "dish": items,
        "predicted_prep_min": base.get(items, 14),
    }


@router.get("/demand/forecast")
def forecast(user: CurrentUser = Depends(get_current_user)):
    return {
        "mock": True,
        "note": MOCK_NOTE,
        "forecast": [
            {"slot": "12:00-12:30", "orders": 22},
            {"slot": "12:30-13:00", "orders": 28},
            {"slot": "19:00-19:30", "orders": 35},
        ],
    }


class RagQuery(BaseModel):
    query: str


@router.post("/customer-support/rag")
def rag(body: RagQuery, user: CurrentUser = Depends(get_current_user)):
    return {
        "mock": True,
        "note": MOCK_NOTE,
        "query": body.query,
        "answer": "Sample SOP answer: reheat Biryani at 75C for 10 min; batch expiry 24h.",
    }


@router.get("/langgraph/status")
def langgraph_status(user: CurrentUser = Depends(get_current_user)):
    return {
        "mock": True,
        "graph": "supervisor -> [order_intelligence, inventory, demand, rag]",
        "connected_model": None,
        "note": "Agents in app/agents/ return fixed outputs; no LLM is connected.",
    }
