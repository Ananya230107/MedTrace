from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from ..shared import store
from ..seed import complaints  # noqa: F401

router = APIRouter()

@router.post("/api/complaints")
def submit_complaint(payload: dict[str, Any]):
    text = str(payload.get("text", "")).strip()
    if not text:
        raise HTTPException(status_code=422, detail="Complaint text is required")
    # Generate a unique complaint ID by examining both seed data and persisted records.
    def _next_complaint_id() -> str:
        # Collect IDs from the in‑memory seed list and the persistent store.
        existing_ids = {c["id"] for c in complaints}
        existing_ids.update(r["id"] for r in store.complaints())
        max_num = 0
        for cid in existing_ids:
            try:
                # Expect format "complaint-<num>"
                num = int(cid.split("-")[-1])
                if num > max_num:
                    max_num = num
            except Exception:
                # Skip malformed IDs
                continue
        return f"complaint-{max_num + 1}"

    next_id = _next_complaint_id()
    complaint = {
        "id": next_id,
        "batch_id": payload.get("batch_id"),
        "text": text,
        "source": "user",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    complaints.append(complaint)
    return store.add_complaint(complaint)

@router.get("/api/complaints/clusters")
def complaint_clusters():
    all_complaints = store.complaints() or complaints
    clusters = []
    batch_ids = sorted(set(item["batch_id"] for item in all_complaints if item["batch_id"]))
    for batch_id in batch_ids:
        cluster_items = [item for item in all_complaints if item["batch_id"] == batch_id]
        texts = [item["text"] for item in cluster_items]
        if len(texts) > 1:
            matrix = TfidfVectorizer(stop_words="english").fit_transform(texts)
            similarity = cosine_similarity(matrix)
            related = sum(1 for row in similarity if any(value >= 0.35 for value in row))
            theme = "Textually similar complaint cluster" if related >= 2 else "Independent batch observations"
        else:
            theme = "Single complaint; not yet clustered"
        clusters.append({"batch_id": batch_id, "count": len(cluster_items), "theme": theme, "items": cluster_items})
    return {"clusters": clusters, "note": "User complaints are not confirmed laboratory findings."}
