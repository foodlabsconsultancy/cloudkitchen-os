from fastapi import APIRouter, Request, Header, HTTPException
import hmac, hashlib, json, uuid
from datetime import datetime
router=APIRouter()
orders_store=[]
def verify(raw,sig,secret): return hmac.compare_digest(hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest(),sig)
def adapt_swiggy(p): return {"order_id":p.get("order_id",str(uuid.uuid4())),"channel":"swiggy","items":p.get("items",[{"name":"Biryani","qty":1}]),"customer":{"id":p.get("customer_id","anon"),"phone_last4":"****"},"total":p.get("total",450),"payment_mode":p.get("payment","online"),"status":"new","created_at":datetime.utcnow().isoformat(),"raw_hash":hashlib.sha256(json.dumps(p).encode()).hexdigest()[:12]}
def adapt_zomato(p): return {"order_id":p.get("orderId",str(uuid.uuid4())),"channel":"zomato","items":p.get("orderItems",[{"name":"Paneer Tikka","qty":1}]),"customer":{"id":p.get("userId","anon"),"phone_last4":"****"},"total":p.get("totalAmount",380),"payment_mode":"online","status":"new","created_at":datetime.utcnow().isoformat(),"raw_hash":hashlib.sha256(json.dumps(p).encode()).hexdigest()[:12]}
@router.post("/swiggy")
async def swiggy_wh(request:Request,x_swiggy_signature:str=Header(None)):
    raw=await request.body()
    if x_swiggy_signature and not verify(raw,x_swiggy_signature,"swiggy_test_secret"): raise HTTPException(401,"Invalid Swiggy sig")
    p=json.loads(raw) if raw else {}; u=adapt_swiggy(p); orders_store.append(u); return {"status":"accepted","unified_order":u}
@router.post("/zomato")
async def zomato_wh(request:Request,x_zomato_signature:str=Header(None)):
    raw=await request.body()
    if x_zomato_signature and not verify(raw,x_zomato_signature,"zomato_test_secret"): raise HTTPException(401,"Invalid Zomato sig")
    p=json.loads(raw) if raw else {}; u=adapt_zomato(p); orders_store.append(u); return {"status":"accepted","unified_order":u}
@router.post("/mock")
async def mock_wh(request:Request):
    p=await request.json(); u=adapt_swiggy(p) if p.get("channel")=="swiggy" else adapt_zomato(p); u["channel"]=p.get("channel","d2c"); orders_store.append(u); return {"status":"accepted","unified_order":u}
@router.get("/orders")
def list_wh(): return orders_store[-50:]
