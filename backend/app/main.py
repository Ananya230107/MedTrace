from io import StringIO
import csv
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .data import BATCHES, COMPANIES, MEDICINES, REAL_ALERTS, SYNTHETIC_ALERTS
from .graph import CorporateGraph
from .store import RecordStore
from .evaluation import entity_resolution_metrics, testing_allocation_evaluation


app = FastAPI(
    title="MedTrace API",
    description="Indian pharmaceutical intelligence and corporate lineage platform",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

corporate_graph = CorporateGraph(COMPANIES)
from .shared import store
cabinet: list[dict[str, Any]] = store.cabinet()


from .api.health import router as health_router
app.include_router(health_router)


from .api.medicines import router as medicines_router
app.include_router(medicines_router)


from .api.batches import router as batches_router
app.include_router(batches_router)


from .api.companies import router as companies_router
app.include_router(companies_router)


@app.get("/api/alerts")
def alerts():
    return {"real": REAL_ALERTS, "synthetic": SYNTHETIC_ALERTS}


from .api.complaints import router as complaints_router
app.include_router(complaints_router)

from .api.petitions import router as petitions_router
app.include_router(petitions_router)





@app.get("/api/testing/priorities")
def testing_priorities():
    return [
        {"batch_id": "batch-D650842", "priority": 0.82, "evidence": "Independent complaint cluster; synthetic evaluation data", "cost": 3},
        {"batch_id": "batch-CRX2501", "priority": 0.31, "evidence": "Low complaint density", "cost": 2},
    ]


@app.post("/api/testing/optimise")
def optimize_testing(payload: dict[str, Any]):
    budget = payload.get("budget", 5)
    candidates = [
        {"id": "batch-D650842", "score": 0.82, "cost": 3, "cluster": "packaging"},
        {"id": "batch-CRX2501", "score": 0.31, "cost": 2, "cluster": "unreported"},
        {"id": "batch-AZT5001", "score": 0.58, "cost": 2, "cluster": "substance"},
    ]
    selected = []
    remaining = budget
    used_clusters = set()
    for candidate in sorted(candidates, key=lambda item: item["score"], reverse=True):
        if candidate["cost"] <= remaining and candidate["cluster"] not in used_clusters:
            selected.append(candidate)
            remaining -= candidate["cost"]
            used_clusters.add(candidate["cluster"])
    return {"budget": budget, "selected": selected, "method": "diversified greedy constrained optimisation", "evaluation_label": "Synthetic/demo until real outcomes are available"}


@app.post("/api/inventory/screen")
async def screen_inventory(file: UploadFile | None = None, payload: dict[str, Any] | None = None):
    if payload:
        batch_numbers = payload.get("batch_numbers", [])
    elif file:
        content = (await file.read()).decode("utf-8")
        reader = csv.DictReader(StringIO(content))
        batch_numbers = [
            str(row.get("batch_number") or row.get("batch") or "").strip()
            for row in reader
            if str(row.get("batch_number") or row.get("batch") or "").strip()
        ]
    else:
        batch_numbers = []
    matches = [
        {"batch": number, "alert": [item for item in SYNTHETIC_ALERTS if item["batch"] == number]}
        for number in batch_numbers
    ]
    return {"results": matches, "synthetic_alerts_only": True}


@app.get("/api/pharmacies")
def pharmacies():
    return [
        {"id": "rx-gurgaon-01", "name": "Apollo Pharmacy", "city": "Gurugram", "credential": "Chain pharmacy listing; verify locally", "verified": False},
        {"id": "rx-mumbai-01", "name": "MedPlus", "city": "Mumbai", "credential": "Chain pharmacy listing; verify locally", "verified": False},
    ]


@app.get("/api/cabinet")
def get_cabinet():
    return store.cabinet()


@app.post("/api/cabinet")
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
    cabinet.append(record)
    return store.add_cabinet(record)


@app.delete("/api/cabinet/{cabinet_id}")
def remove_cabinet(cabinet_id: str):
    if not store.remove_cabinet(cabinet_id):
        raise HTTPException(status_code=404, detail="Cabinet record not found")
    return {"deleted": True, "id": cabinet_id}


@app.get("/api/evaluation")
def evaluation():
    return {
        "entity_resolution": entity_resolution_metrics(),
        "testing_allocation": testing_allocation_evaluation(),
        "status": "labelled synthetic and manually defined evaluation data",
    }


@app.get("/api/notifications")
def notifications():
    return [{"id": "notice-1", "type": "demo", "message": "D650842 has a synthetic alert record. This is not a confirmed real-world recall.", "batch_id": "batch-D650842"}]


handler = Mangum(app)
