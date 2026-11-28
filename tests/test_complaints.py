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
    # Record initial count
    initial = len(store.complaints())
    payload = {"batch_id": "batch-D650842", "text": "New synthetic complaint"}
    resp = client.post("/api/complaints", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"].startswith("complaint-")
    # Verify persisted
    after = store.complaints()
    assert len(after) == initial + 1
    # The latest complaint should match payload (text)
    latest = after[0]
    assert latest["text"] == "New synthetic complaint"
    assert latest["batch_id"] == "batch-D650842"

def test_complaint_clusters_structure():
    resp = client.get("/api/complaints/clusters")
    assert resp.status_code == 200
    json = resp.json()
    assert "clusters" in json and isinstance(json["clusters"], list)
    assert "note" in json and isinstance(json["note"], str)
    # Ensure each cluster entry has required keys
    for c in json["clusters"]:
        assert set(c.keys()) == {"batch_id", "count", "theme", "items"}
        for item in c["items"]:
            assert "text" in item and "batch_id" in item
