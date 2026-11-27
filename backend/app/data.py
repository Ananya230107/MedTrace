from datetime import date


MEDICINES = [
    {
        "id": "med-crocin-advance",
        "name": "Crocin Advance",
        "formulation": "Paracetamol 500 mg",
        "manufacturer": "GlaxoSmithKline Pharmaceuticals",
        "manufacturer_id": "company-gsk",
        "brand": "Crocin",
    },
    {
        "id": "med-dolo-650",
        "name": "Dolo-650",
        "formulation": "Paracetamol 650 mg",
        "manufacturer": "Micro Labs Limited",
        "manufacturer_id": "company-microlabs",
        "brand": "Dolo",
    },
    {
        "id": "med-azithral-500",
        "name": "Azithral 500",
        "formulation": "Azithromycin 500 mg",
        "manufacturer": "Alembic Pharmaceuticals",
        "manufacturer_id": "company-alembic",
        "brand": "Azithral",
    },
]

BATCHES = [
    {
        "id": "batch-CRX2501",
        "medicine_id": "med-crocin-advance",
        "batch_number": "CRX2501",
        "expiry": "2027-08",
        "mfg_date": "2025-09",
        "manufacturer": "GlaxoSmithKline Pharmaceuticals",
        "manufacturing_address": "Nashik, Maharashtra",
        "regulatory_status": "No MedTrace alert match",
        "alert_count": 0,
        "source": "synthetic",
    },
    {
        "id": "batch-D650842",
        "medicine_id": "med-dolo-650",
        "batch_number": "D650842",
        "expiry": "2027-05",
        "mfg_date": "2025-06",
        "manufacturer": "Micro Labs Limited",
        "manufacturing_address": "Verna, Goa",
        "regulatory_status": "Demo records only",
        "alert_count": 1,
        "source": "synthetic",
    },
]

COMPANIES = [
    {
        "id": "company-gsk",
        "name": "GlaxoSmithKline Pharmaceuticals Limited",
        "cin": "L67120MH1947PLC006854",
        "type": "Company",
        "status": "verified_public_corporate_record",
    },
    {
        "id": "company-microlabs",
        "name": "Micro Labs Limited",
        "cin": "U24230KA1979PTC003255",
        "type": "Company",
        "status": "demo_label",
    },
    {
        "id": "company-alembic",
        "name": "Alembic Pharmaceuticals Limited",
        "cin": "L24230GJ2010PLC061123",
        "type": "Company",
        "status": "verified_public_corporate_record",
    },
]

REAL_ALERTS = [
    {
        "id": "cdsco-alert-source-index",
        "medicine": "CDSCO NSQ alert archive",
        "batch": None,
        "manufacturer": None,
        "finding": "Public CDSCO source index linked; individual records require verification and structured acquisition.",
        "date": "2026-11-27",
        "source_url": "https://cdsco.gov.in/opencms/opencms/en/",
        "source_type": "official",
        "data_type": "source_metadata",
    }
]

SYNTHETIC_ALERTS = [
    {
        "id": "demo-alert-001",
        "medicine": "Dolo-650",
        "batch": "D650842",
        "manufacturer": "Micro Labs Limited",
        "finding": "Simulated laboratory observation used only for interface and workflow demonstration.",
        "date": "2025-11-18",
        "source_url": "https://example.org/demo-evidence",
        "source_type": "synthetic",
        "data_type": "synthetic",
    }
]
