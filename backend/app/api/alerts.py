'''Alerts API router.

This module extracts the existing ``/api/alerts`` endpoint from ``main.py``
and places it into its own ``APIRouter`` so that the application can be
modularised without altering behaviour.

The endpoint returns a JSON object with two keys – ``real`` and ``synthetic`` –
containing the alert records defined in :pymod:`backend.app.data`.
''' 

from fastapi import APIRouter

from ..data import REAL_ALERTS, SYNTHETIC_ALERTS

router = APIRouter()

@router.get("/api/alerts")
def alerts() -> dict[str, list[dict]]:
    """Return the static alert collections.

    The response mirrors the original implementation in ``main.py``:
    ``{"real": REAL_ALERTS, "synthetic": SYNTHETIC_ALERTS}``
    """
    return {"real": REAL_ALERTS, "synthetic": SYNTHETIC_ALERTS}
