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
store = RecordStore()
cabinet: list[dict[str, Any]] = store.cabinet()
petitions: list[dict[str, Any]] = [
    {
        "id": "petition-d650842",
        "batch_id": "batch-D650842",
        "title": "Independent verification for D650842",
        "description": "Synthetic demo petition: request independent testing for a batch.",
        "signatures": 184,
        "status": "Demo",
    }
]
complaints: list[dict[str, Any]] = [
    {"id": "complaint-1", "batch_id": "batch-D650842", "text": "Tablet packaging seal looked damaged", "source": "synthetic"},
    {"id": "complaint-2", "batch_id": "batch-D650842", "text": "Blister foil was broken when opened", "source": "synthetic"},
]


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "medtrace-api", "data_mode": "mixed"}


@app.get("/api/stats")
def stats():
    return {
        "medicines": len(MEDICINES),
        "batches": len(BATCHES),
        "companies": len(COMPANIES),
        "official_alert_records": len(REAL_ALERTS),
        "synthetic_alert_records": len(SYNTHETIC_ALERTS),
        "graph_nodes": corporate_graph.graph.number_of_nodes(),
    }


@app.get("/api/medicines/search")
def search_medicines(q: str = ""):
    query = q.lower().strip()
    if not query:
        return MEDICINES
    return [item for item in MEDICINES if query in item["name"].lower() or query in item["formulation"].lower()]


@app.post("/api/medicines/verify")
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


@app.get("/api/batches/{batch_id}")
def batch_detail(batch_id: str):
    batch = next((item for item in BATCHES if item["id"] == batch_id), None)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    medicine = next((item for item in MEDICINES if item["id"] == batch["medicine_id"]), None)
    alerts = [item for item in REAL_ALERTS + SYNTHETIC_ALERTS if item["batch"] == batch["batch_number"] or item["medicine"] == batch["manufacturer"]]
    return {"batch": batch, "medicine": medicine, "alerts": alerts}


@app.get("/api/companies/search")
def search_companies(q: str = ""):
    return corporate_graph.resolve(q) if q else COMPANIES


@app.get("/api/companies/{company_id}")
def company_detail(company_id: str):
    company = next((item for item in COMPANIES if item["id"] == company_id), None)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    priority = 42 if company["status"] == "demo_label" else 18
    return {**company, "investigation_priority": priority, "explanation": "Priority is a transparent lead-ranking value, not a safety or wrongdoing score."}


@app.get("/api/companies/{company_id}/graph")
def company_graph(company_id: str):
    return corporate_graph.to_react_flow(company_id)


@app.get("/api/companies/{company_id}/timeline")
def company_timeline(company_id: str):
    company = next((item for item in COMPANIES if item["id"] == company_id), None)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    alerts = [item for item in SYNTHETIC_ALERTS if company["name"] in item["manufacturer"]]
    return {"company": company["name"], "events": alerts}


@app.get("/api/alerts")
def alerts():
    return {"real": REAL_ALERTS, "synthetic": SYNTHETIC_ALERTS}


@app.get("/api/petitions")
def get_petitions():
    persisted = store.petitions()
    return persisted or petitions


@app.post("/api/petitions")
def create_petition(payload: dict[str, Any]):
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


@app.post("/api/petitions/{petition_id}/sign")
def sign_petition(petition_id: str):
    petition = store.sign_petition(petition_id)
    if petition:
        return petition
    for item in petitions:
        if item["id"] == petition_id:
            item["signatures"] += 1
            return item
    raise HTTPException(status_code=404, detail="Petition not found")


@app.post("/api/complaints")
def submit_complaint(payload: dict[str, Any]):
    text = str(payload.get("text", "")).strip()
    if not text:
        raise HTTPException(status_code=422, detail="Complaint text is required")
    complaint = {
        "id": f"complaint-{len(complaints) + 1}",
        "batch_id": payload.get("batch_id"),
        "text": text,
        "source": "user",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    complaints.append(complaint)
    return store.add_complaint(complaint)


@app.get("/api/complaints/clusters")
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
