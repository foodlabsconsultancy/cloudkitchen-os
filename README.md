# CloudKitchen OS v1.1 - Production

## All 3 Features Implemented
1. Razorpay + GST e-invoice (HSN 9963, Sec 9(5))
2. FSSAI batch tracking + QR mandate Aug 2025
3. LangGraph agents with Ollama function calling

## Run MacBook
```bash
colima start --cpu 4 --memory 8 --disk 60
docker compose up -d postgres redis ollama
ollama pull llama3.2:3b && ollama pull nomic-embed-text
docker compose up -d api
open http://localhost:8000/docs
```

## APIs
- POST /api/webhooks/swiggy + HMAC
- POST /api/v1/payments/create-order
- POST /api/v1/payments/gst/invoice
- POST /api/v1/fssai/batch
- GET /api/v1/agents/langgraph/status

## Frontend
Use artifact: CloudKitchen OS v1.1 dashboard html

## Compliance
DPDP Act 2023, FSSAI FoSCoS, GST Sec 9(5), PCI-DSS tokenization
