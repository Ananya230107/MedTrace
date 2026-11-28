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

def test_get_petitions_initial():
    # Should return seed petitions when no persisted records exist
    resp = client.get("/api/petitions")
    assert resp.status_code == 200
    data = resp.json()
    # Seed contains exactly one petition (as defined in seed.py)
    assert isinstance(data, list)
    assert len(data) >= 1
    assert data[0]["id"].startswith("petition-")

def test_create_petition_and_persistence():
    initial = len(store.petitions())
    payload = {"batch_id": "batch-D650842", "title": "Test Petition", "description": "Test description"}
    resp = client.post("/api/petitions", json=payload)
    assert resp.status_code == 200
    created = resp.json()
    assert created["id"].startswith("petition-")
    assert created["batch_id"] == "batch-D650842"
    # Verify persisted store now contains the new petition
    after = store.petitions()
    assert len(after) == initial + 1
    # The latest persisted petition should match the created one
    latest = after[0]
    assert latest["id"] == created["id"]
    assert latest["title"] == "Test Petition"

def test_sign_petition_increment():
    # Create a petition first
    payload = {"batch_id": "batch-D650842", "title": "Sign Test", "description": ""}
    resp = client.post("/api/petitions", json=payload)
    pid = resp.json()["id"]
    # Initial signatures should be 1
    assert resp.json()["signatures"] == 1
    # Sign it
    sign_resp = client.post(f"/api/petitions/{pid}/sign")
    assert sign_resp.status_code == 200
    signed = sign_resp.json()
    assert signed["signatures"] == 2
    # Sign again
    sign_resp2 = client.post(f"/api/petitions/{pid}/sign")
    assert sign_resp2.status_code == 200
    assert sign_resp2.json()["signatures"] == 3

def test_two_sequential_petitions_unique_ids():
    initial = len(store.petitions())
    payload1 = {"batch_id": "batch-D650842", "title": "First", "description": ""}
    payload2 = {"batch_id": "batch-D650842", "title": "Second", "description": ""}
    resp1 = client.post("/api/petitions", json=payload1)
    resp2 = client.post("/api/petitions", json=payload2)
    assert resp1.status_code == 200
    assert resp2.status_code == 200
    id1 = resp1.json()["id"]
    id2 = resp2.json()["id"]
    assert id1 != id2
    assert id1.startswith("petition-") and id2.startswith("petition-")
    after = len(store.petitions())
    assert after == initial + 2
