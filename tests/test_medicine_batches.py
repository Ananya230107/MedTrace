import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

@pytest.mark.parametrize("medicine_id,expected_count", [
    ("med-crocin-advance", 1),
    ("med-dolo-650", 1),
    ("med-azithral-500", 0),
])
def test_get_medicine_batches_success(medicine_id, expected_count):
    response = client.get(f"/api/medicines/{medicine_id}/batches")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == expected_count

def test_get_medicine_batches_not_found():
    response = client.get("/api/medicines/unknown-medicine/batches")
    assert response.status_code == 404
    assert response.json().get("detail") == "Medicine not found"
