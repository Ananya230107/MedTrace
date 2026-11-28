import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_alerts_structure():
    response = client.get("/api/alerts")
    assert response.status_code == 200
    data = response.json()
    # Must contain both keys
    assert "real" in data and "synthetic" in data
    # Both should be lists
    assert isinstance(data["real"], list)
    assert isinstance(data["synthetic"], list)
    # Verify each item is a dict with expected fields (id, source_type, etc.)
    for item in data["real"] + data["synthetic"]:
        assert isinstance(item, dict)
        assert "id" in item
        assert "source_type" in item
