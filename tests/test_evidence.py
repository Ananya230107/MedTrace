import pytest
from fastapi.testclient import TestClient

from backend.app.auth import Principal, current_principal
from backend.app.briefs import build_investigation_brief
from backend.app.main import app


@pytest.fixture
def investigator_client():
    client = TestClient(app)
    response = client.post(
        "/api/auth/login",
        json={"username": "investigator", "password": "MedTraceDemo123!"},
    )
    assert response.status_code == 200
    yield client


def test_evidence_endpoints_fail_closed_without_cognito_configuration(monkeypatch):
    monkeypatch.delenv("COGNITO_ISSUER_URL", raising=False)
    monkeypatch.delenv("COGNITO_APP_CLIENT_ID", raising=False)
    response = TestClient(app).get("/api/investigations/batch-D650842")
    assert response.status_code == 503
    assert response.json()["detail"] == "Cognito authentication is not configured."


def test_evidence_upload_extracts_and_links_documents(investigator_client):
    response = investigator_client.post(
        "/api/evidence",
        data={
            "batch_id": "batch-D650842",
            "source_type": "laboratory_result",
        },
        files={"file": ("lab-result.txt", b"Test result: failed", "text/plain")},
    )
    assert response.status_code == 201
    evidence = response.json()
    assert evidence["extracted_text"] == "Test result: failed"
    assert len(evidence["sha256"]) == 64

    workspace = investigator_client.get("/api/investigations/batch-D650842")
    assert workspace.status_code == 200
    assert evidence["id"] in {item["id"] for item in workspace.json()["evidence"]}
    assert evidence["id"] in {
        node["id"] for node in workspace.json()["evidence_graph"]["nodes"]
    }


def test_citizen_cannot_upload_investigator_evidence():
    client = TestClient(app)
    assert client.post(
        "/api/auth/login",
        json={"username": "citizen", "password": "MedTraceDemo123!"},
    ).status_code == 200
    response = client.post(
        "/api/evidence",
        data={
            "batch_id": "batch-D650842",
            "source_type": "official_record",
        },
        files={"file": ("record.txt", b"Official record", "text/plain")},
    )
    report_response = client.post(
        "/api/reports",
        json={"batch_id": "batch-D650842", "text": "Seal damage observed."},
    )
    assert response.status_code == 403
    assert report_response.status_code == 201
    assert report_response.json()["source_type"] == "citizen_report"


def test_citizen_report_is_linked_into_investigator_workspace(investigator_client):
    client = TestClient(app)
    assert client.post(
        "/api/auth/login",
        json={"username": "citizen", "password": "MedTraceDemo123!"},
    ).status_code == 200
    response = client.post(
        "/api/reports",
        json={"batch_id": "batch-D650842", "text": "Packaging seal was open."},
    )

    workspace = investigator_client.get("/api/investigations/batch-D650842").json()
    assert response.status_code == 201
    assert response.json()["id"] in {
        item.get("evidence_id")
        for item in workspace["citizen_reports"]
        if item.get("evidence_id")
    }
    assert workspace["citizen_report_intelligence"]["reported_count"] >= 1


def test_doctor_role_cannot_view_investigator_workspace():
    client = TestClient(app)
    assert client.post(
        "/api/auth/login",
        json={"username": "doctor", "password": "MedTraceDemo123!"},
    ).status_code == 200
    response = client.get("/api/investigations/batch-D650842")
    assert response.status_code == 403


def test_conflict_candidates_coverage_and_pdf_brief(investigator_client):
    for file_name, text in (
        ("lab-pass.txt", b"Laboratory result passed"),
        ("lab-fail.txt", b"Laboratory result failed"),
    ):
        response = investigator_client.post(
            "/api/evidence",
            data={
                "batch_id": "batch-CRX2501",
                "source_type": "laboratory_result",
            },
            files={"file": (file_name, text, "text/plain")},
        )
        assert response.status_code == 201

    workspace = investigator_client.get("/api/investigations/batch-CRX2501").json()
    assert workspace["conflicts"][0]["type"] == "contradictory_test_language"
    assert "official_record" in workspace["coverage"]["gaps"]

    brief = investigator_client.get("/api/investigations/batch-CRX2501/brief.pdf")
    assert brief.status_code == 200
    assert brief.headers["content-type"] == "application/pdf"
    assert brief.content.startswith(b"%PDF-1.4")


def test_evidence_endpoint_paths_are_registered_once():
    counts = {}
    for route in app.routes:
        for method in getattr(route, "methods", set()):
            if method in {"HEAD", "OPTIONS"}:
                continue
            key = (method, route.path)
            counts[key] = counts.get(key, 0) + 1
    assert all(count == 1 for count in counts.values())


def test_pdf_generator_emits_a_readable_pdf():
    from pypdf import PdfReader
    from io import BytesIO

    pdf = PdfReader(BytesIO(build_investigation_brief(["Evidence reference: batch-D650842"])))
    assert "batch-D650842" in pdf.pages[0].extract_text()


def test_pdf_upload_extracts_embedded_text(investigator_client):
    content = build_investigation_brief(["Laboratory result: within specification"])
    response = investigator_client.post(
        "/api/evidence",
        data={"batch_id": "batch-CRX2501", "source_type": "laboratory_result"},
        files={"file": ("result.pdf", content, "application/pdf")},
    )
    assert response.status_code == 201
    assert "within specification" in response.json()["extracted_text"]


def test_regulatory_source_list_is_authenticated(investigator_client):
    response = investigator_client.get("/api/regulatory/sources")
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "on-demand availability checks"
    assert data["sources"][0]["id"] == "cdsco-opencms"
    assert data["sources"][0]["access_status"] in {"not_checked", "reachable", "http_error", "connection_error", "rejected_redirect"}


def test_regulatory_refresh_checks_allowlisted_source(monkeypatch):
    class FakeResponse:
        status = 200
        headers = {
            "content-type": "text/html",
            "last-modified": "Sat, 28 Nov 2026 10:00:00 GMT",
            "etag": '"source-version"',
        }

        def __enter__(self):
            return self

        def __exit__(self, _type, _value, _traceback):
            return None

        def geturl(self):
            return "https://cdsco.gov.in/opencms/opencms/en/"

    import backend.app.regulatory as regulatory

    monkeypatch.setattr(
        regulatory,
        "urlopen",
        lambda _request, timeout: FakeResponse() if timeout == 10 else None,
    )
    client = TestClient(app)
    assert client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "MedTraceDemo123!"},
    ).status_code == 200
    response = client.post("/api/regulatory/refresh")

    assert response.status_code == 200
    result = response.json()["checks"][0]
    assert result["access_status"] == "reachable"
    assert result["etag"] == '"source-version"'
    assert "does not ingest" in response.json()["note"]
