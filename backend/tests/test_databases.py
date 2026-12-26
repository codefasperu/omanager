import json
import base64
import hashlib
import hmac
import re
from uuid import UUID, uuid4

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.models import Base, DatabaseAccessAudit, DatabaseOperation, Deployment, Project, User
from app.security import hash_password
from app.settings import Settings


def test_database_operations_are_scoped_authorized_and_encrypt_creation_secrets() -> None:
    encryption_key = Fernet.generate_key()
    cipher = Fernet(encryption_key)
    settings = Settings(
        database_url="sqlite://",
        database_name="test",
        database_user="test",
        database_password=SecretStr("test"),
        jwt_secret=SecretStr("t" * 48),
        secrets_encryption_key=SecretStr(encryption_key.decode()),
        bootstrap_admin_email="admin@example.com",
        bootstrap_admin_password=SecretStr("not-used-for-this-test-password"),
        public_origin="https://manager.test",
        cookie_secure=True,
    )
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    project_id = uuid4()
    other_project_id = uuid4()
    admin_id = uuid4()
    client_id = uuid4()
    deployment_id = uuid4()
    with Session(engine) as db:
        admin = User(id=admin_id, email="admin@example.com", password_hash=hash_password("test-password"), role="super_admin", is_active=True)
        client_user = User(id=client_id, email="client@example.com", password_hash=hash_password("test-password"), role="client", is_active=True)
        project = Project(id=project_id, name="Managed", odoo_version="19.0", postgres_version="16")
        other_project = Project(id=other_project_id, name="Draft", odoo_version="19.0", postgres_version="16")
        project.deployment = Deployment(
            id=deployment_id,
            port=8100,
            status="ready",
            stage="Odoo disponible",
            encrypted_config=b"encrypted-config",
            encrypted_db_password=b"encrypted-password",
            requested_by=admin_id,
            postgres_container_id="postgres-container",
            odoo_container_id="odoo-container",
            encrypted_sso_secret=cipher.encrypt(b"s" * 32),
            sso_bridge_status="ready",
            sso_bridge_version=2,
        )
        db.add_all([admin, client_user, project, other_project])
        db.commit()

    origin = {"Origin": settings.public_origin}
    payload = {
        "name": "cliente_nuevo",
        "admin_email": "owner@example.com",
        "admin_password": "a-strong-admin-password",
    }
    with TestClient(create_app(settings, engine), base_url=settings.public_origin) as http:
        databases_url = f"/api/projects/{project_id}/databases"
        assert http.get(databases_url).status_code == 401
        assert http.post(databases_url, json=payload, headers=origin).status_code == 401

        assert http.post("/api/auth/login", json={"email": "client@example.com", "password": "test-password"}, headers=origin).status_code == 200
        assert http.get(databases_url).status_code == 403
        assert http.post(databases_url, json=payload, headers=origin).status_code == 403
        assert http.post("/api/auth/logout", headers=origin).status_code == 204

        assert http.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password"}, headers=origin).status_code == 200
        listed = http.get(databases_url)
        assert listed.status_code == 200
        assert listed.json()["kind"] == "list"
        assert listed.json()["status"] == "queued"
        recent_listing = http.get(databases_url)
        assert recent_listing.status_code == 200, recent_listing.text
        assert recent_listing.json()["id"] == listed.json()["id"]
        assert http.get(f"/api/projects/{other_project_id}/database-operations/{listed.json()['id']}").status_code == 404
        users = http.get(f"{databases_url}/test1/users")
        assert users.status_code == 200
        assert users.json()["kind"] == "users"
        assert users.json()["status"] == "queued"
        user_operation_id = UUID(users.json()["id"])
        user_result = [{"id": 8, "name": "Support User", "login": "support@example.com"}]
        with Session(engine) as db:
            user_operation = db.get(DatabaseOperation, user_operation_id)
            assert user_operation is not None
            user_operation.status = "completed"
            user_operation.encrypted_result = cipher.encrypt(json.dumps(user_result).encode())
            db.commit()
        fetched_users = http.get(f"/api/projects/{project_id}/database-operations/{user_operation_id}")
        assert fetched_users.status_code == 200
        assert fetched_users.json()["users"] == user_result
        with Session(engine) as db:
            user_operation = db.get(DatabaseOperation, user_operation_id)
            assert user_operation is not None and user_operation.result is None
            assert b"support@example.com" not in user_operation.encrypted_result
        with Session(engine) as db:
            inventory = db.get(DatabaseOperation, UUID(listed.json()["id"]))
            assert inventory is not None
            inventory.status = "completed"
            inventory.result = ["test1"]
            db.commit()

        connect_url = f"{databases_url}/test1/connect"
        assert http.post(connect_url, data={"user_id": "2"}).status_code == 403
        invalid_user = http.post(connect_url, data={"user_id": "1"}, headers=origin)
        assert invalid_user.status_code == 422
        connected = http.post(connect_url, data={"user_id": "2"}, headers=origin)
        assert connected.status_code == 200
        assert connected.headers["cache-control"] == "no-store"
        assert connected.headers["referrer-policy"] == "no-referrer"
        token_match = re.search(r'name="ticket" value="([^"]+)"', connected.text)
        assert token_match
        token = token_match.group(1)
        encoded_payload, encoded_signature = token.split(".")
        with Session(engine) as db:
            deployment = db.get(Deployment, deployment_id)
            assert deployment is not None and deployment.encrypted_sso_secret is not None
            signing_key = cipher.decrypt(deployment.encrypted_sso_secret)
        expected_signature = hmac.new(signing_key, encoded_payload.encode(), hashlib.sha256).digest()
        assert base64.urlsafe_b64decode(encoded_signature + "=" * (-len(encoded_signature) % 4)) == expected_signature
        ticket_payload = json.loads(base64.urlsafe_b64decode(encoded_payload + "=" * (-len(encoded_payload) % 4)))
        assert ticket_payload["db"] == "test1"
        assert ticket_payload["uid"] == 2
        with Session(engine) as db:
            audit = db.query(DatabaseAccessAudit).filter_by(ticket_id=ticket_payload["jti"]).one()
            assert audit.requested_by == admin_id
            assert audit.database_name == "test1"
            assert audit.odoo_user_id == 2
            assert token not in repr(audit)

        invalid_name = http.post(databases_url, json={**payload, "name": "bad-name"}, headers=origin)
        assert invalid_name.status_code == 422
        invalid_password = http.post(databases_url, json={**payload, "admin_password": "short"}, headers=origin)
        assert invalid_password.status_code == 422

        created = http.post(databases_url, json=payload, headers=origin)
        assert created.status_code == 202
        assert created.json()["database_name"] == payload["name"]
        assert payload["admin_password"] not in created.text
        with Session(engine) as db:
            operation = db.get(DatabaseOperation, UUID(created.json()["id"]))
            assert operation is not None and operation.encrypted_payload is not None
            assert payload["admin_password"].encode() not in operation.encrypted_payload
            cipher = Fernet(settings.secrets_encryption_key.get_secret_value().encode())
            assert json.loads(cipher.decrypt(operation.encrypted_payload))["admin_password"] == payload["admin_password"]

        draft_response = http.get(f"/api/projects/{other_project_id}/databases")
        assert draft_response.status_code == 409
