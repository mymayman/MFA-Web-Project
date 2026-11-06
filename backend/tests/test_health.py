from fastapi.testclient import TestClient

from app.main import app


def test_health():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "m-pay"}


def test_auth_not_implemented():
    response = TestClient(app).post("/api/login", json={"email": "x@example.com", "password": "dummy"})
    assert response.status_code == 404
