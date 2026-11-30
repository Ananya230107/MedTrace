from fastapi import APIRouter, HTTPException
from typing import Any
from ..data import BATCHES, MEDICINES, REAL_ALERTS, SYNTHETIC_ALERTS

router = APIRouter()

@router.get("/api/batches/{batch_id}")
def batch_detail(batch_id: str):
    batch = next((item for item in BATCHES if item["id"] == batch_id), None)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    medicine = next((item for item in MEDICINES if item["id"] == batch["medicine_id"]), None)
    alerts = [item for item in REAL_ALERTS + SYNTHETIC_ALERTS if item["batch"] == batch["batch_number"] or item["medicine"] == batch["manufacturer"]]
    return {"batch": batch, "medicine": medicine, "alerts": alerts}
