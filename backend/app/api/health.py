from fastapi import APIRouter
from ..data import MEDICINES, BATCHES, COMPANIES, REAL_ALERTS, SYNTHETIC_ALERTS
from ..graph import CorporateGraph

router = APIRouter()

# Re‑create the corporate graph instance for stats endpoint
corporate_graph = CorporateGraph(COMPANIES)

@router.get("/api/health")
def health():
    return {"status": "ok", "service": "medtrace-api", "data_mode": "mixed"}

@router.get("/api/stats")
def stats():
    return {
        "medicines": len(MEDICINES),
        "batches": len(BATCHES),
        "companies": len(COMPANIES),
        "official_alert_records": len(REAL_ALERTS),
        "synthetic_alert_records": len(SYNTHETIC_ALERTS),
        "graph_nodes": corporate_graph.graph.number_of_nodes(),
    }
