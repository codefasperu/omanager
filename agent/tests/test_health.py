from fastapi.testclient import TestClient

from app.main import app


def test_readiness_reports_proxy_status(monkeypatch) -> None:
    monkeypatch.setattr("app.main.docker_proxy_reachable", lambda: True)
    response = TestClient(app).get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "docker_proxy": "reachable"}


def test_readiness_fails_when_proxy_is_unavailable(monkeypatch) -> None:
    monkeypatch.setattr("app.main.docker_proxy_reachable", lambda: False)
    response = TestClient(app).get("/health/ready")
    assert response.status_code == 503
    assert response.json()["dependency"] == "docker_socket_proxy"
