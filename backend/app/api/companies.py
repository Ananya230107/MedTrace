from fastapi import APIRouter, HTTPException
from typing import Any
from ..data import COMPANIES, MEDICINES, BATCHES, REAL_ALERTS, SYNTHETIC_ALERTS
from ..graph import CorporateGraph

router = APIRouter()

# Create a corporate graph instance for the router (same data as main)
corporate_graph = CorporateGraph(COMPANIES)

@router.get("/api/companies/search")
def search_companies(q: str = ""):
    return corporate_graph.resolve(q) if q else COMPANIES

@router.get("/api/companies/{company_id}")
def company_detail(company_id: str):
    company = next((item for item in COMPANIES if item["id"] == company_id), None)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    priority = 42 if company["status"] == "demo_label" else 18
    return {**company, "investigation_priority": priority, "explanation": "Priority is a transparent lead-ranking value, not a safety or wrongdoing score."}

@router.get("/api/companies/{company_id}/graph")
def company_graph(company_id: str):
    return corporate_graph.to_react_flow(company_id)

@router.get("/api/companies/{company_id}/timeline")
def company_timeline(company_id: str):
    company = next((item for item in COMPANIES if item["id"] == company_id), None)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    alerts = [item for item in SYNTHETIC_ALERTS if company["name"] in item["manufacturer"]]
    return {"company": company["name"], "events": alerts}
