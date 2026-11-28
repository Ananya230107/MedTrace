from fastapi import APIRouter
from typing import Any
from ..data import MEDICINES, BATCHES, REAL_ALERTS, SYNTHETIC_ALERTS

router = APIRouter()

@router.get("/api/medicines/search")
def search_medicines(q: str = ""):
    query = q.lower().strip()
    if not query:
        return MEDICINES
    return [item for item in MEDICINES if query in item["name"].lower() or query in item["formulation"].lower()]

@router.post("/api/medicines/verify")
def verify_medicine(payload: dict[str, Any]):
    medicine = payload.get("medicine", "").strip().lower()
    batch_number = payload.get("batch", "").strip()
    medicine_match = next((m for m in MEDICINES if m["name"].lower() == medicine), None)
    batch_match = next((b for b in BATCHES if b["batch_number"].lower() == batch_number.lower()), None)
    if medicine_match or batch_match:
        result = batch_match or {
            "id": "unknown-batch",
            "medicine_id": medicine_match["id"] if medicine_match else None,
            "batch_number": batch_number or None,
            "manufacturer": medicine_match["manufacturer"] if medicine_match else None,
            "manufacturing_address": None,
            "regulatory_status": "No matching MedTrace demo record",
            "alert_count": 0,
            "source": "unknown",
        }
        return {"match": True, "verified": False, "result": result, "warning": "A QR code or database match does not independently establish authenticity."}
    return {"match": False, "verified": False, "warning": "No matching record found. Absence of an alert does not establish safety."}
