import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_testing_priorities_structure():
    resp = client.get("/api/testing/priorities")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    for entry in data:
        assert isinstance(entry, dict)
        assert "batch_id" in entry
        assert "priority" in entry
        assert "evidence" in entry
        assert "cost" in entry

def test_testing_optimise_logic():
    payload = {"budget": 5}
    resp = client.post("/api/testing/optimise", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["budget"] == 5
    assert isinstance(data["selected"], list)
    # Ensure selected respects cost and distinct clusters
    total_cost = sum(item["cost"] for item in data["selected"])
    assert total_cost <= 5
    # exact total cost and expected ids for budget 5
    assert total_cost == 5
    selected_ids = [item["id"] for item in data["selected"]]
    assert selected_ids == ["batch-D650842", "batch-AZT5001"]
    clusters = {item["cluster"] for item in data["selected"]}
    assert len(clusters) == len(data["selected"])  # no duplicate clusters
