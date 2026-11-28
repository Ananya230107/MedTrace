from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone
from typing import Any

from ..store import RecordStore
from ..seed import petitions  # noqa: F401

router = APIRouter()



@router.get("/api/petitions")
def get_petitions():
    store = RecordStore()
    persisted = store.petitions()
    return persisted or petitions

@router.post("/api/petitions")
def create_petition(payload: dict[str, Any]):
    store = RecordStore()
    petition = {
        "id": f"petition-{len(petitions) + 1}",
        "batch_id": payload.get("batch_id"),
        "title": payload.get("title", "Batch testing petition"),
        "description": payload.get("description", ""),
        "signatures": 1,
        "status": "Open",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    petitions.append(petition)
    return store.add_petition(petition)

@router.post("/api/petitions/{petition_id}/sign")
def sign_petition(petition_id: str):
    store = RecordStore()
    petition = store.sign_petition(petition_id)
    if petition:
        return petition
    for item in petitions:
        if item["id"] == petition_id:
            item["signatures"] += 1
            return item
    raise HTTPException(status_code=404, detail="Petition not found")
