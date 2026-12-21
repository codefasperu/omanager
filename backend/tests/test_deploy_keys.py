from uuid import uuid4

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.models import Base, DeployKey, User
from app.security import hash_password
from app.settings import Settings


def test_deploy_keys_are_encrypted_and_restricted_to_administrators() -> None:
    encryption_key = Fernet.generate_key()
    settings = Settings(
        database_url="sqlite://",
        database_name="test",
        database_user="test",
        database_password=SecretStr("test"),
        jwt_secret=SecretStr("t" * 48),
        secrets_encryption_key=SecretStr(encryption_key.decode("ascii")),
        bootstrap_admin_email="admin@example.com",
        bootstrap_admin_password=SecretStr("not-used-for-this-test-password"),
        public_origin="https://manager.test",
        cookie_secure=True,
    )
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=uuid4(), email="admin@example.com", password_hash=hash_password("test-password"), role="super_admin", is_active=True))
        db.add(User(id=uuid4(), email="client@example.com", password_hash=hash_password("test-password"), role="client", is_active=True))
        db.commit()

    origin = {"Origin": settings.public_origin}
    payload = {"repository": "Example/Private"}
    with TestClient(create_app(settings, engine), base_url=settings.public_origin) as client:
        assert client.get("/api/deploy-keys").status_code == 401
        assert client.post("/api/auth/login", json={"email": "client@example.com", "password": "test-password"}, headers=origin).status_code == 200
        assert client.post("/api/deploy-keys", json=payload, headers=origin).status_code == 403
        assert client.post("/api/auth/logout", headers=origin).status_code == 204
        assert client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password"}, headers=origin).status_code == 200
        assert client.post("/api/deploy-keys", json=payload, headers={"Origin": "https://other.test"}).status_code == 403
        assert client.post("/api/deploy-keys", json={"repository": "https://token@github.com/org/repo"}, headers=origin).status_code == 422
        response = client.post("/api/deploy-keys", json=payload, headers=origin)
        assert response.status_code == 201
        body = response.json()
        assert body["repository"] == "example/private"
        assert body["public_key"].startswith("ssh-ed25519 ")
        assert set(body) == {"id", "repository", "public_key", "created_at"}
        assert client.post("/api/deploy-keys", json=payload, headers=origin).status_code == 409
        assert client.get("/api/deploy-keys").json() == [body]

        with Session(engine) as db:
            stored = db.scalar(select(DeployKey).where(DeployKey.repository == "example/private"))
            assert stored is not None
            assert b"PRIVATE KEY" not in stored.encrypted_private_key
            private_bytes = Fernet(encryption_key).decrypt(stored.encrypted_private_key)
            private_key = serialization.load_ssh_private_key(private_bytes, password=None)
            public = private_key.public_key().public_bytes(
                serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH
            ).decode("ascii")
            assert public == body["public_key"]


def test_invalid_encryption_key_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(secrets_encryption_key=SecretStr("not-a-valid-key"))
