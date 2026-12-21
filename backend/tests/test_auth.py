from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from pydantic import SecretStr

from app.main import create_app
from app.models import Base, User
from app.security import SESSION_COOKIE, hash_password, verify_password
from app.settings import Settings


def test_login_me_logout_and_same_origin_protection() -> None:
    settings = Settings(
        database_url="sqlite://",
        database_name="test",
        database_user="test",
        database_password=SecretStr("test"),
        jwt_secret=SecretStr("t" * 48),
        bootstrap_admin_email="admin@example.com",
        bootstrap_admin_password=SecretStr("not-used-for-this-test-password"),
        public_origin="https://manager.test",
        cookie_secure=True,
    )
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(
            User(
                id=uuid4(),
                email="admin@example.com",
                password_hash=hash_password("correct-horse-battery-staple"),
                role="super_admin",
                is_active=True,
            )
        )
        db.commit()

    app = create_app(settings, engine)
    origin = {"Origin": settings.public_origin}
    with TestClient(app, base_url=settings.public_origin) as client:
        assert client.get("/api/auth/me").status_code == 401
        assert client.post("/api/auth/login", json={"email": "admin@example.com", "password": "x"}).status_code == 403
        failed_login = client.post(
            "/api/auth/login",
            json={"email": "admin@example.com", "password": "incorrect-password"},
            headers=origin,
        )
        assert failed_login.status_code == 401

        login = client.post(
            "/api/auth/login",
            json={"email": "admin@example.com", "password": "correct-horse-battery-staple"},
            headers=origin,
        )
        assert login.status_code == 200
        cookie = login.headers["set-cookie"]
        assert f"{SESSION_COOKIE}=" in cookie
        assert "httponly" in cookie.lower()
        assert "secure" in cookie.lower()
        assert "samesite=strict" in cookie.lower()

        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["role"] == "super_admin"
        assert "password_hash" not in me.json()

        logout = client.post("/api/auth/logout", headers=origin)
        assert logout.status_code == 204
        assert client.get("/api/auth/me").status_code == 401


def test_password_hash_is_not_reversible() -> None:
    hashed = hash_password("a-long-test-password")
    assert hashed != "a-long-test-password"
    assert verify_password("a-long-test-password", hashed)
    assert not verify_password("wrong-password", hashed)


def test_local_origin_rejects_other_hosts() -> None:
    settings = Settings(
        database_url="sqlite://",
        database_name="test",
        database_user="test",
        database_password=SecretStr("test"),
        jwt_secret=SecretStr("t" * 48),
        bootstrap_admin_email="admin@example.com",
        bootstrap_admin_password=SecretStr("not-used-for-this-test-password"),
        public_origin="http://localhost:84",
        cookie_secure=True,
    )
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)

    with TestClient(create_app(settings, engine), base_url=settings.public_origin) as client:
        payload = {"email": "admin@example.com", "password": "incorrect-password"}
        assert client.post("/api/auth/login", json=payload, headers={"Origin": "http://127.0.0.1:84"}).status_code == 403
        assert client.post("/api/auth/login", json=payload, headers={"Origin": settings.public_origin}).status_code == 401
