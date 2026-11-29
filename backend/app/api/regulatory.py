from fastapi import APIRouter, Depends

from ..auth import Principal, require_access_roles
from ..regulatory import RegulatoryMonitor
from ..shared import store


router = APIRouter(tags=["regulatory monitoring"])
monitor = RegulatoryMonitor(store)


@router.get("/api/regulatory/sources")
def regulatory_sources(
    _principal: Principal = Depends(
        require_access_roles("investigator", "administrator")
    ),
):
    return {"sources": monitor.sources(), "mode": "on-demand availability checks"}


@router.post("/api/regulatory/refresh")
def refresh_regulatory_sources(
    _principal: Principal = Depends(require_access_roles("administrator")),
):
    return {
        "checks": monitor.refresh(),
        "note": "Availability metadata only; this does not ingest or verify regulatory notices.",
    }
