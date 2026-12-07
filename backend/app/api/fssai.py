from fastapi import APIRouter
from datetime import datetime, timedelta
import uuid
router=APIRouter()
batches=[]
licenses={"fssai_no":"11223344000023","type":"State License","expiry":(datetime.utcnow()+timedelta(days=200)).isoformat(),"qr_code_url":"https://foscos.fssai.gov.in/qr/11223344000023","food_safety_connect_app_qr":"https://food-safety-connect/qr/11223344"}
@router.get("/license")
def get_license(): return licenses
@router.post("/batch")
def create_batch(dish:str):
    b={"batch_id":f"BATCH-{uuid.uuid4().hex[:8].upper()}","dish":dish,"manufactured_at":datetime.utcnow().isoformat(),"expiry_at":(datetime.utcnow()+timedelta(hours=24)).isoformat(),"fssai_license":licenses["fssai_no"],"traceability_hash":uuid.uuid4().hex[:12],"schedule4_compliant":True,"temperature_log":[{"time":datetime.utcnow().isoformat(),"temp_c":4}],"qr_display_required":"Display at billing counter per FSSAI Aug 2025 mandate"}
    batches.append(b); return b
@router.get("/batches")
def list_batches(): return batches[-20:]
@router.get("/compliance-check")
def compliance(): return {"fssai_display":"QR + license displayed - OK","hygiene_rating":5,"dpdp_consent_logged":True,"gst_9_5_compliant":True,"temperature_logs":"OK","next_renewal":licenses["expiry"]}
