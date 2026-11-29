import csv
import hashlib
import io
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import PurePath
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from pypdf import PdfReader
from pypdf.errors import PdfReadError, WrongPasswordError

from ..auth import Principal, require_access_roles
from ..briefs import brief_filename, build_investigation_brief
from ..data import BATCHES, COMPANIES, REAL_ALERTS, SYNTHETIC_ALERTS
from ..evidence_store import EvidenceStore
from ..graph import CorporateGraph
from ..seed import complaints
from ..shared import store


router = APIRouter(tags=["evidence and investigations"])
evidence_store = EvidenceStore(store)
corporate_graph = CorporateGraph(COMPANIES)
MAX_EVIDENCE_BYTES = 10 * 1024 * 1024
ALLOWED_SOURCE_TYPES = {
    "official_record",
    "laboratory_result",
    "citizen_report",
    "regulatory_notice",
    "other",
}
_POSITIVE_FINDINGS = re.compile(r"\b(passed|compliant|within specification)\b", re.I)
_NEGATIVE_FINDINGS = re.compile(
    r"\b(failed|non-compliant|out of specification)\b", re.I
)


class CitizenReport(BaseModel):
    batch_id: str
    text: str


def _extract_text(file_name: str, content: bytes) -> tuple[str, str]:
    extension = PurePath(file_name).suffix.lower()
    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(status_code=415, detail="The uploaded file is not a valid PDF.")
        try:
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                raise HTTPException(
                    status_code=422,
                    detail="Encrypted PDFs cannot be extracted.",
                )
            extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        except (PdfReadError, WrongPasswordError, ValueError) as exc:
            raise HTTPException(
                status_code=422,
                detail="The PDF could not be parsed.",
            ) from exc
        if not extracted.strip():
            raise HTTPException(
                status_code=422,
                detail="No embedded PDF text was found; scanned-document OCR is not supported.",
            )
        return extracted, "application/pdf"

    media_types = {
        ".txt": "text/plain",
        ".csv": "text/csv",
        ".json": "application/json",
    }
    media_type = media_types.get(extension)
    if not media_type:
        raise HTTPException(
            status_code=415,
            detail="Supported evidence formats are PDF, TXT, CSV, and JSON.",
        )
    try:
        extracted = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=422,
            detail="Text evidence must use UTF-8 encoding.",
        ) from exc
    if extension == ".json":
        try:
            json.loads(extracted)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=422, detail="The JSON evidence is invalid.") from exc
    elif extension == ".csv":
        try:
            list(csv.reader(io.StringIO(extracted)))
        except csv.Error as exc:
            raise HTTPException(status_code=422, detail="The CSV evidence is invalid.") from exc
    if not extracted.strip():
        raise HTTPException(status_code=422, detail="The uploaded document is empty.")
    return extracted, media_type


def _batch_investigation(batch_id: str) -> dict[str, Any]:
    batch = next((item for item in BATCHES if item["id"] == batch_id), None)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    evidence = evidence_store.for_batch(batch_id)
    persisted_reports = store.complaints()
    report_records = persisted_reports or complaints
    reports = [
        item
        for item in report_records
        if item.get("batch_id") in {batch_id, batch["batch_number"]}
    ]
    reports.extend(
        {
            "id": item["id"],
            "batch_id": item["batch_id"],
            "text": item["extracted_text"],
            "source": "citizen_portal",
            "created_at": item["created_at"],
            "evidence_id": item["id"],
        }
        for item in evidence
        if item["source_type"] == "citizen_report"
    )
    evidence_types = {item["source_type"] for item in evidence}
    if reports:
        evidence_types.add("citizen_report")
    required_types = [
        "official_record",
        "laboratory_result",
        "citizen_report",
        "regulatory_notice",
    ]
    coverage_gaps = [source for source in required_types if source not in evidence_types]
    positive = [
        item["id"]
        for item in evidence
        if _POSITIVE_FINDINGS.search(item["extracted_text"])
    ]
    negative = [
        item["id"]
        for item in evidence
        if _NEGATIVE_FINDINGS.search(item["extracted_text"])
    ]
    conflicts = []
    if positive and negative:
        conflicts.append(
            {
                "type": "contradictory_test_language",
                "supporting_evidence_ids": positive,
                "contradicting_evidence_ids": negative,
                "note": "Keyword-based candidate only; an investigator must review the source documents.",
            }
        )

    alerts = [
        item
        for item in REAL_ALERTS + SYNTHETIC_ALERTS
        if item.get("batch") == batch["batch_number"]
        or item.get("manufacturer") == batch["manufacturer"]
    ]
    resolution = corporate_graph.resolve(batch["manufacturer"])
    company_matches = [
        {
            "id": company_id,
            "name": next(item["name"] for item in COMPANIES if item["id"] == company_id),
            "basis": "name match; requires source verification",
        }
        for company_id in resolution["exact"]
    ]
    company_matches.extend(
        {
            **item,
            "basis": "fuzzy name candidate; not an established identity",
        }
        for item in resolution["fuzzy"]
        if item["id"] not in {match["id"] for match in company_matches}
    )

    nodes = [
        {"id": batch_id, "type": "batch", "label": batch["batch_number"]}
    ] + [
        {
            "id": item["id"],
            "type": "evidence",
            "label": item["file_name"],
            "source_type": item["source_type"],
        }
        for item in evidence
    ] + [
        {
            "id": item["id"],
            "type": "company_candidate",
            "label": item["name"],
            "status": "unverified",
        }
        for item in company_matches
    ]
    edges = [
        {
            "id": f"{item['id']}->{batch_id}",
            "source": item["id"],
            "target": batch_id,
            "relation": "LINKED_TO_BATCH",
        }
        for item in evidence
    ] + [
        {
            "id": f"{item['id']}~{batch_id}",
            "source": item["id"],
            "target": batch_id,
            "relation": "CANDIDATE_MANUFACTURER_NAME_MATCH",
            "status": "unverified",
        }
        for item in company_matches
    ]
    return {
        "batch": batch,
        "evidence": [
            {key: value for key, value in item.items() if key != "extracted_text"}
            for item in evidence
        ],
        "evidence_graph": {"nodes": nodes, "edges": edges},
        "corporate_entity_candidates": company_matches,
        "alerts": alerts,
        "citizen_reports": reports,
        "citizen_report_intelligence": {
            "reported_count": len(reports),
            "sources": sorted(
                {
                    item.get("source", "citizen_portal")
                    for item in reports
                }
            ),
            "note": "Community reports are observations for review, not confirmed findings.",
        },
        "coverage": {
            "covered_sources": sorted(evidence_types),
            "gaps": coverage_gaps,
            "note": "Coverage reports linked records only; it does not assess evidence quality or establish safety.",
        },
        "conflicts": conflicts,
        "conflict_detection": "Transparent keyword screening; candidates require human review.",
    }


@router.post("/api/evidence", status_code=201)
async def ingest_evidence(
    batch_id: str = Form(...),
    source_type: str = Form(...),
    file: UploadFile = File(...),
    principal: Principal = Depends(
        require_access_roles("citizen", "doctor", "pharmacist", "investigator", "administrator")
    ),
):
    if source_type not in ALLOWED_SOURCE_TYPES:
        raise HTTPException(status_code=422, detail="Unsupported evidence source_type.")
    if source_type != "citizen_report" and not principal.roles.intersection(
        {"investigator", "administrator"}
    ):
        raise HTTPException(
            status_code=403,
            detail="Only investigators may submit documentary evidence.",
        )
    if not any(item["id"] == batch_id for item in BATCHES):
        raise HTTPException(status_code=404, detail="Batch not found")
    raw_name = (file.filename or "").replace("\\", "/").split("/")[-1].strip()
    if not raw_name or "\x00" in raw_name:
        raise HTTPException(status_code=422, detail="A valid evidence filename is required.")
    content = await file.read(MAX_EVIDENCE_BYTES + 1)
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded document is empty.")
    if len(content) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=413, detail="Evidence files are limited to 10 MiB.")
    extracted_text, media_type = _extract_text(raw_name, content)
    record = {
        "id": f"evidence-{uuid.uuid4().hex}",
        "batch_id": batch_id,
        "file_name": raw_name,
        "media_type": media_type,
        "sha256": hashlib.sha256(content).hexdigest(),
        "source_type": source_type,
        "extracted_text": extracted_text,
        "object_key": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    return evidence_store.save(record, content)


@router.post("/api/reports", status_code=201)
def submit_citizen_report(
    payload: CitizenReport,
    _principal: Principal = Depends(require_access_roles("citizen")),
):
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Report text is required.")
    if len(text) > 10_000:
        raise HTTPException(status_code=422, detail="Reports are limited to 10,000 characters.")
    if not any(item["id"] == payload.batch_id for item in BATCHES):
        raise HTTPException(status_code=404, detail="Batch not found")
    content = text.encode("utf-8")
    record = {
        "id": f"report-{uuid.uuid4().hex}",
        "batch_id": payload.batch_id,
        "file_name": "citizen-report.txt",
        "media_type": "text/plain",
        "sha256": hashlib.sha256(content).hexdigest(),
        "source_type": "citizen_report",
        "extracted_text": text,
        "object_key": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    return evidence_store.save(record, content)


@router.get("/api/evidence/{evidence_id}")
def get_evidence(
    evidence_id: str,
    _principal: Principal = Depends(require_access_roles("investigator", "administrator")),
):
    record = evidence_store.get(evidence_id)
    if not record:
        raise HTTPException(status_code=404, detail="Evidence not found")
    return record


@router.get("/api/investigations/{batch_id}")
def investigation_workspace(
    batch_id: str,
    _principal: Principal = Depends(require_access_roles("investigator", "administrator")),
):
    return _batch_investigation(batch_id)


@router.get("/api/investigations/{batch_id}/brief.pdf")
def investigation_brief(
    batch_id: str,
    _principal: Principal = Depends(require_access_roles("investigator", "administrator")),
):
    investigation = _batch_investigation(batch_id)
    evidence = evidence_store.for_batch(batch_id)
    lines = [
        "MedTrace Investigation Brief",
        "Trace the evidence. Understand the record.",
        f"Batch: {investigation['batch']['batch_number']} ({batch_id})",
        f"Manufacturer: {investigation['batch']['manufacturer']}",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        f"Linked evidence records: {len(evidence)}",
        "Evidence index (ID | filename | SHA-256):",
    ]
    lines.extend(
        f"{item['id']} | {item['file_name']} | {item['sha256']}"
        for item in evidence[:35]
    )
    if len(evidence) > 35:
        lines.append(
            f"{len(evidence) - 35} additional evidence items are indexed in the workspace."
        )
    lines.append("Coverage gaps: " + (", ".join(investigation["coverage"]["gaps"]) or "none"))
    lines.append(f"Candidate conflicts: {len(investigation['conflicts'])}")
    lines.append(f"Regulatory records: {len(investigation['alerts'])}")
    lines.append(f"Citizen reports: {len(investigation['citizen_reports'])}")
    lines.append(
        "Limitations: candidate leads and keyword conflicts require human verification; "
        "this brief is not a finding of safety, quality, or wrongdoing."
    )
    pdf = build_investigation_brief(lines)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{brief_filename(batch_id)}"'
        },
    )
