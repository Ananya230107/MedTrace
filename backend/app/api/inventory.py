import csv
import io
from typing import Any

from fastapi import APIRouter, File, UploadFile

from ..data import REAL_ALERTS, SYNTHETIC_ALERTS


router = APIRouter(tags=["inventory screening"])


@router.post("/api/inventory/screen")
async def screen_inventory(
    file: UploadFile | None = File(default=None),
    payload: dict[str, Any] | None = None,
):
    if payload:
        batch_numbers = [
            str(item).strip()
            for item in payload.get("batch_numbers", [])
            if str(item).strip()
        ]
    elif file:
        content = await file.read()
        if len(content) > 5 * 1024 * 1024:
            return {"detail": "Inventory CSV is limited to 5 MiB"}
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        batch_numbers = [
            str(row.get("batch_number") or row.get("batch") or "").strip()
            for row in reader
            if str(row.get("batch_number") or row.get("batch") or "").strip()
        ]
    else:
        batch_numbers = []

    matches = []
    for number in dict.fromkeys(batch_numbers):
        alerts = [
            item
            for item in REAL_ALERTS + SYNTHETIC_ALERTS
            if item.get("batch") == number
        ]
        matches.append(
            {
                "batch": number,
                "alert": alerts,
                "matched_alert_count": len(alerts),
                "screening_status": "alert_match" if alerts else "no_loaded_alert_match",
            }
        )
    return {
        "results": matches,
        "synthetic_alerts_only": True,
        "screening_scope": "Matches only against records loaded in MedTrace.",
    }
