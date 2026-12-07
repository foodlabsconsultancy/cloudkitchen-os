from langchain_core.tools import tool
@tool
def check_kitchen_capacity(current_orders:int)->str:
    '''Check kitchen capacity'''
    return f"Capacity {current_orders}/20, can accept: {current_orders<20}"
@tool
def check_inventory_stock(dish:str)->str:
    '''Check inventory'''
    stocks={"Biryani":"Chicken 12.5kg OK","Paneer Tikka":"Paneer 3.2kg LOW"}; return stocks.get(dish,"OK")
@tool
def generate_fssai_batch(dish:str)->str:
    '''Generate FSSAI batch'''
    return f"Batch BATCH-{dish[:3].upper()}-123 created, expiry 24h, QR required per Aug 2025"
@tool
def redact_pii(text:str)->str:
    '''Redact PII DPDP Act'''
    return text.replace("9876543210","****3210")
# In prod:
# from langchain_ollama import ChatOllama
# llm=ChatOllama(model="llama3.2:3b",base_url="http://localhost:11434")
# llm_with_tools=llm.bind_tools([check_kitchen_capacity,check_inventory_stock,generate_fssai_batch,redact_pii])
