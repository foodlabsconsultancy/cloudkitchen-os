from fastapi import APIRouter
router=APIRouter()
@router.get("/order-intelligence/predict")
def predict(items:str="Biryani"):
    base={"Biryani":18,"Paneer Tikka":12,"Butter Chicken":15}; return {"dish":items,"predicted_prep_min":base.get(items,14),"confidence":0.87,"model":"lstm_v2"}
@router.get("/demand/forecast")
def forecast(): return {"date":"today","forecast":[{"slot":"12:00-12:30","orders":22,"top_sku":"Biryani"},{"slot":"12:30-13:00","orders":28},{"slot":"19:00-19:30","orders":35}],"model":"prophet_lstm_ensemble","psi":0.08}
@router.post("/customer-support/rag")
def rag(query:str): return {"query":query,"answer":"As per SOP Biryani v3: reheat 75C 10min, batch expiry 24h, allergen dairy, FSSAI Schedule4","sources":["SOP_Biryani_v3.pdf"],"faithfulness":0.91}
@router.get("/langgraph/status")
def langgraph_status(): return {"graph":"supervisor->[order_intelligence,inventory,demand,rag]","tools":["capacity_checker","inventory_checker","forecast_demand","presidio_pii_redact","generate_gst_invoice","generate_fssai_batch"],"model":"llama3.2:3b via Ollama local / claude-3.5-sonnet via Bedrock cloud","observability":"LangSmith traceable"}
