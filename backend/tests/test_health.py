from fastapi.testclient import TestClient

from app.main import app


def test_health():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "m-pay"}


def test_frontend_is_served_by_backend():
    response = TestClient(app).get("/")
    assert response.status_code == 200
    assert "M-PAY" in response.text
    assert "/app.js" in response.text
    assert "react" not in response.text.lower()


def test_auth_not_implemented():
    response = TestClient(app).post("/api/login", json={"email": "x@example.com", "password": "dummy"})
    assert response.status_code in (404, 405)
