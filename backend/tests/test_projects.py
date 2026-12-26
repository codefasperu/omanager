from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import create_app
from cryptography.fernet import Fernet

from app.models import Base, Deployment, Project, ProjectRepository, User
from app.security import hash_password
from app.settings import Settings


def test_project_drafts_are_authenticated_and_do_not_accept_credentials() -> None:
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
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id=uuid4(), email="admin@example.com", password_hash=hash_password("test-password"), role="super_admin", is_active=True))
        db.add(User(id=uuid4(), email="client@example.com", password_hash=hash_password("test-password"), role="client", is_active=True))
        db.commit()

    origin = {"Origin": settings.public_origin}
    payload = {
        "name": "Odoo 19",
        "odoo_version": "19.0",
        "postgres_version": "16",
        "repositories": [
            {"repository": "OCA/web", "branch": "19.0"},
            {"repository": "example/private", "branch": "19.0"},
        ],
    }
    with TestClient(create_app(settings, engine), base_url=settings.public_origin) as client:
        assert client.get("/api/projects").status_code == 401
        assert client.post("/api/auth/login", json={"email": "client@example.com", "password": "test-password"}, headers=origin).status_code == 200
        assert client.get("/api/projects").status_code == 403
        assert client.post("/api/projects", json=payload, headers=origin).status_code == 403
        assert client.post("/api/auth/logout", headers=origin).status_code == 204
        assert client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password"}, headers=origin).status_code == 200
        assert client.post("/api/projects", json=payload, headers={"Origin": "https://other.test"}).status_code == 403
        invalid = {**payload, "repositories": [{"repository": "https://token@github.com/org/repo", "branch": "19.0"}]}
        assert client.post("/api/projects", json=invalid, headers=origin).status_code == 422
        invalid_branch = {**payload, "repositories": [{"repository": "OCA/web", "branch": "../secret"}]}
        assert client.post("/api/projects", json=invalid_branch, headers=origin).status_code == 422
        created = client.post("/api/projects", json=payload, headers=origin)
        assert created.status_code == 201
        assert created.json()["repositories"] == [
            {"repository": "https://github.com/OCA/web", "branch": "19.0"},
            {"repository": "https://github.com/example/private", "branch": "19.0"},
        ]
        assert client.get("/api/projects").json() == [created.json()]
        with Session(engine) as db:
            db.add(Project(name="Anterior", odoo_version="19.0", postgres_version="16", repositories=[
                ProjectRepository(repository="../anterior", branch="19.0", position=0),
            ]))
            db.commit()
        response = client.get("/api/projects")
        assert response.status_code == 200
        assert any(item["repositories"][0]["repository"] == "../anterior" for item in response.json())


def test_repository_urls_and_destination_collisions() -> None:
    from pydantic import ValidationError
    import pytest

    from app.schemas import ProjectCreate

    project = {"name": "Test", "odoo_version": "19.0", "postgres_version": "16"}
    repos = [
        {"repository": "https://github.com/OCA/web.git", "branch": "19.0"},
        {"repository": "https://gitlab.com/group/subgroup/contract.git", "branch": "19.0"},
    ]
    assert ProjectCreate(**project, repositories=repos).repositories[1].repository == repos[1]["repository"]
    for url in [
        "http://github.com/OCA/web.git", "https://user:password@github.com/OCA/web.git",
        "https://github.com/OCA/web.git?token=secret", "https://127.0.0.1/OCA/web.git",
        "https://github.com/OCA/../web.git", "file:///tmp/repo", "https://github.com/OCA/%2e%2e",
    ]:
        with pytest.raises(ValidationError):
            ProjectCreate(**project, repositories=[{"repository": url, "branch": "19.0"}])
    for other in ["https://gitlab.com/oca/web.git", "https://gitlab.com/OCA/web/subproject.git"]:
        with pytest.raises(ValidationError):
            ProjectCreate(**project, repositories=[repos[0], {"repository": other, "branch": "19.0"}])


def test_deployment_validates_permissions_config_and_protects_secrets() -> None:
    settings = Settings(
        database_url="sqlite://",
        database_name="test", database_user="test", database_password=SecretStr("test"),
        jwt_secret=SecretStr("t" * 48),
        secrets_encryption_key=SecretStr(Fernet.generate_key().decode()),
        bootstrap_admin_email="admin@example.com",
        bootstrap_admin_password=SecretStr("not-used-for-this-test-password"),
        public_origin="https://manager.test", cookie_secure=True,
    )
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all([
            User(id=uuid4(), email="admin@example.com", password_hash=hash_password("test-password"), role="super_admin", is_active=True),
            User(id=uuid4(), email="client@example.com", password_hash=hash_password("test-password"), role="client", is_active=True),
        ])
        db.commit()
    origin = {"Origin": settings.public_origin}
    project = {"name": "Test", "odoo_version": "19.0", "postgres_version": "16", "repositories": []}
    secret = "this-is-a-master-password"
    payload = {"port": 8100, "master_password": secret, "odoo_config": "[options]\nworkers = 2\n"}
    with TestClient(create_app(settings, engine), base_url=settings.public_origin) as client:
        assert client.post("/api/auth/login", json={"email": "admin@example.com", "password": "test-password"}, headers=origin).status_code == 200
        project_id = client.post("/api/projects", json=project, headers=origin).json()["id"]
        second_id = client.post("/api/projects", json=project, headers=origin).json()["id"]
        assert client.put(f"/api/projects/{project_id}", json={**project, "name": "Edited"}, headers=origin).json()["name"] == "Edited"

        invalid = client.post(f"/api/projects/{project_id}/deploy", json={**payload, "odoo_config": "[options]\ndb_password = hidden\n"}, headers=origin)
        assert invalid.status_code == 422
        assert secret not in invalid.text and "hidden" not in invalid.text
        invalid = client.post(f"/api/projects/{project_id}/deploy", json={**payload, "master_password": "bad"}, headers=origin)
        assert invalid.status_code == 422 and '"bad"' not in invalid.text
        assert client.post(f"/api/projects/{project_id}/deploy", json={**payload, "master_password": secret + "\u2028db_host = evil"}, headers=origin).status_code == 422
        assert client.post(f"/api/projects/{project_id}/deploy", json={**payload, "master_password": " " + secret}, headers=origin).status_code == 422
        assert client.post(f"/api/projects/{project_id}/deploy", json={**payload, "odoo_config": "[options]\nxmlrpc_port = 9999"}, headers=origin).status_code == 422
        assert client.post(f"/api/projects/{project_id}/deploy", json={**payload, "odoo_config": "[options]\nserver_wide_modules = web"}, headers=origin).status_code == 422
        created = client.post(f"/api/projects/{project_id}/deploy", json=payload, headers=origin)
        assert created.status_code == 202
        assert secret not in created.text
        assert created.json()["deployment"]["status"] == "queued"
        assert client.put(f"/api/projects/{project_id}", json=project, headers=origin).status_code == 409
        assert client.post(f"/api/projects/{second_id}/deploy", json=payload, headers=origin).status_code == 409
        with Session(engine) as db:
            deployment = db.query(Deployment).one()
            assert secret.encode() not in deployment.encrypted_config
            cipher = Fernet(settings.secrets_encryption_key.get_secret_value().encode())
            assert secret.encode() in cipher.decrypt(deployment.encrypted_config)
            assert len(cipher.decrypt(deployment.encrypted_db_password)) > 20
            assert deployment.encrypted_sso_secret is not None
            sso_secret = cipher.decrypt(deployment.encrypted_sso_secret)
            assert len(sso_secret) == 32
            assert sso_secret not in created.text.encode()
        assert client.post("/api/auth/logout", headers=origin).status_code == 204
        assert client.post("/api/auth/login", json={"email": "client@example.com", "password": "test-password"}, headers=origin).status_code == 200
        assert client.post(f"/api/projects/{second_id}/deploy", json=payload, headers=origin).status_code == 403
