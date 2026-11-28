from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone
from typing import Any

from ..shared import store  # noqa: F401
from ..seed import petitions  # noqa: F401

router = APIRouter()



@router.get("/api/petitions")
def get_petitions():
    # Use the shared store instance imported above
    # Use shared store instance
    persisted = store.petitions()
    return persisted or petitions

@router.post("/api/petitions")
def create_petition(payload: dict[str, Any]):
    # use shared store instance
    # store is imported from ..shared

    # Generate a unique petition ID by examining both seed data and persisted records.
    def _next_petition_id() -> str:
        # Gather IDs from the seed list and persisted store.
        existing_ids = {p["id"] for p in petitions}
        existing_ids.update(r["id"] for r in store.petitions())
        max_num = 0
        for pid in existing_ids:
            try:
                num = int(pid.split("-")[-1])
                if num > max_num:
                    max_num = num
            except Exception:
                continue
        return f"petition-{max_num + 1}"

    petition = {
        "id": _next_petition_id(),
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
    # use shared store instance
    # store is imported from ..shared

    petition = store.sign_petition(petition_id)
    if petition:
        return petition
    for item in petitions:
        if item["id"] == petition_id:
            item["signatures"] += 1
            return item
    raise HTTPException(status_code=404, detail="Petition not found")
