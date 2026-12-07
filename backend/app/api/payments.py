from fastapi import APIRouter, Request, Header, HTTPException
import hmac, hashlib, json, uuid
from datetime import datetime
router=APIRouter()
RAZORPAY_SECRET="rzp_test_secret"
def verify(raw,sig): return hmac.compare_digest(hmac.new(RAZORPAY_SECRET.encode(),raw,hashlib.sha256).hexdigest(),sig)
@router.post("/razorpay/webhook")
async def rzp_wh(request:Request,x_razorpay_signature:str=Header(None)):
    raw=await request.body()
    if x_razorpay_signature and not verify(raw,x_razorpay_signature): raise HTTPException(401,"Invalid Razorpay sig")
    p=json.loads(raw) if raw else {}; return {"status":"ok","event":p.get("event","payment.captured")}
@router.post("/create-order")
def create_order(amount:int,order_id:str):
    return {"id":f"order_{uuid.uuid4().hex[:10]}","amount":amount*100,"currency":"INR","receipt":order_id,"status":"created"}
@router.post("/gst/invoice")
def gst_invoice(order_id:str,total:float,is_interstate:bool=False):
    gst_rate=0.05; taxable=round(total/(1+gst_rate),2); gst_amount=round(total-taxable,2)
    if is_interstate: igst=gst_amount; cgst=sgst=0
    else: igst=0; cgst=sgst=round(gst_amount/2,2)
    return {"invoice_no":f"CK-{datetime.utcnow().strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}","order_id":order_id,"hsn":"9963","taxable_value":taxable,"cgst":cgst,"sgst":sgst,"igst":igst,"total":total,"gst_compliance":"Sec 9(5) ECO liable","irn":uuid.uuid4().hex[:16],"qr":"https://foscos.fssai.gov.in/invoice/"+order_id}
@router.get("/gst/gstr1")
def gstr1(month:str="2026-08"): return {"month":month,"b2c":[{"invoice_no":"CK-202608-ABC","taxable":857,"cgst":21.4,"sgst":21.4}],"total_taxable":857}
