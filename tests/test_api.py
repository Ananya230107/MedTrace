from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_medicine_search():
    response = client.get("/api/medicines/search?q=dolo")
    assert response.status_code == 200
    assert any(item["name"] == "Dolo-650" for item in response.json())


def test_company_graph():
    response = client.get("/api/companies/company-gsk/graph")
    assert response.status_code == 200
    data = response.json()
    assert data["nodes"]
    assert data["edges"]


def test_synthetic_alert_is_labelled():
    response = client.get("/api/alerts")
    data = response.json()
    assert all(item["source_type"] == "synthetic" for item in data["synthetic"])


def test_testing_optimisation():
    response = client.post("/api/testing/optimise", json={"budget": 5})
    assert response.status_code == 200
    data = response.json()
    assert data["selected"]
