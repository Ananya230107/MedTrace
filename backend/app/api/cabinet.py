from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException

from ..data import BATCHES, MEDICINES
from ..shared import store


router = APIRouter(tags=["medicine cabinet"])


@router.get("/api/cabinet")
def get_cabinet():
    return store.cabinet()


@router.post("/api/cabinet")
def add_cabinet(payload: dict[str, Any]):
    batch = next((item for item in BATCHES if item["id"] == payload.get("batch_id")), None)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    medicine = next((item for item in MEDICINES if item["id"] == batch["medicine_id"]), None)
    record = {
        **batch,
        "medicine_name": medicine["name"] if medicine else None,
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }
    return store.add_cabinet(record)


@router.delete("/api/cabinet/{cabinet_id}")
def remove_cabinet(cabinet_id: str):
    if not store.remove_cabinet(cabinet_id):
        raise HTTPException(status_code=404, detail="Cabinet record not found")
    return {"deleted": True, "id": cabinet_id}
