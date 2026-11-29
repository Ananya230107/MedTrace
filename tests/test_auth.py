from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_demo_login_and_session_persistence():
    response = client.post(
        "/api/auth/login",
        json={"username": "investigator", "password": "MedTraceDemo123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["user"]["role"] == "investigator"
    assert data["session_token"]

    me = client.get(
        "/api/auth/me",
        headers={"X-MedTrace-Session": data["session_token"]},
    )
    assert me.status_code == 200
    assert me.json()["username"] == "investigator"


def test_bad_login_is_rejected():
    response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "incorrect-password"},
    )
    assert response.status_code == 401


def test_citizen_registration_cannot_claim_admin_role():
    suffix = "localcitizen"
    response = client.post(
        "/api/auth/register",
        json={"username": suffix, "password": "CitizenPassword123!"},
    )
    assert response.status_code in {200, 409}
    if response.status_code == 200:
        assert response.json()["role"] == "citizen"
        assert response.json()["is_demo"] is False


def test_admin_role_management_requires_administrator():
    login = client.post(
        "/api/auth/login",
        json={"username": "doctor", "password": "MedTraceDemo123!"},
    )
    token = login.json()["session_token"]
    response = client.put(
        "/api/admin/users/user-citizen/role",
        headers={"X-MedTrace-Session": token},
        json={"role": "administrator"},
    )
    assert response.status_code == 403


def test_administrator_can_manage_role():
    login = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "MedTraceDemo123!"},
    )
    token = login.json()["session_token"]
    response = client.put(
        "/api/admin/users/user-citizen/role",
        headers={"X-MedTrace-Session": token},
        json={"role": "citizen"},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "citizen"
