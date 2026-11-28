import os
import tempfile

# Isolated temporary SQLite DB for tests
_temp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ["MEDTRACE_DB_PATH"] = _temp_db.name

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.shared import store

client = TestClient(app)

def test_complaint_empty_text():
    response = client.post("/api/complaints", json={"text": ""})
    assert response.status_code == 422
    assert response.json()["detail"] == "Complaint text is required"

def test_complaint_submission_and_persistence():
    initial = len(store.complaints())
    payload = {"batch_id": "batch-D650842", "text": "New synthetic complaint"}
    resp = client.post("/api/complaints", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"].startswith("complaint-")
    after = store.complaints()
    assert len(after) == initial + 1
    latest = after[0]
    assert latest["text"] == "New synthetic complaint"
    assert latest["batch_id"] == "batch-D650842"

def test_complaint_clusters_structure():
    resp = client.get("/api/complaints/clusters")
    assert resp.status_code == 200
    json = resp.json()
    assert "clusters" in json and isinstance(json["clusters"], list)
    assert "note" in json and isinstance(json["note"], str)
    for c in json["clusters"]:
        assert set(c.keys()) == {"batch_id", "count", "theme", "items"}
        for item in c["items"]:
            assert "text" in item and "batch_id" in item

def test_multiple_complaint_unique_ids():
    initial = len(store.complaints())
    payload1 = {"batch_id": "batch-D650842", "text": "First synthetic complaint"}
    payload2 = {"batch_id": "batch-D650842", "text": "Second synthetic complaint"}
    resp1 = client.post("/api/complaints", json=payload1)
    resp2 = client.post("/api/complaints", json=payload2)
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    id1 = resp1.json()["id"]
    id2 = resp2.json()["id"]
    assert id1 != id2
    assert id1.startswith("complaint-") and id2.startswith("complaint-")
    after = len(store.complaints())
    assert after == initial + 2
