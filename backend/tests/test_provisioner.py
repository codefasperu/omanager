import tarfile
import json
import base64
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet

from app.models import DatabaseOperation, Deployment
from app.provisioner import ODOO_DATABASE_CREATE_SCRIPT, ProvisionError, clone_repositories, create_addons_archive, create_project_database, create_sso_addon_archive, get_owned_container, list_project_database_users, list_project_databases, public_addresses, public_git_proxy, render_odoo_config, restart_odoo_with_secrets, upload_secret


def test_secret_delivery_and_configuration() -> None:
    calls = []

    class Socket:
        def settimeout(self, timeout):
            calls.append(("timeout", timeout))

        def sendall(self, value):
            calls.append(("sent", value))

        def shutdown(self, mode):
            calls.append(("shutdown", mode))

        def recv(self, size):
            return b""

    class Stream:
        _sock = Socket()
        _response = SimpleNamespace(close=lambda: calls.append(("response closed",)))

        def close(self):
            calls.append(("closed",))

    class Api:
        def exec_create(self, identifier, command, stdin):
            calls.append(("create", identifier, command, stdin))
            return {"Id": "exec-id"}

        def exec_start(self, identifier, socket):
            return Stream()

        def exec_inspect(self, identifier):
            return {"ExitCode": 0}

    container = SimpleNamespace(id="container-id", client=SimpleNamespace(api=Api()))
    upload_secret(container, "password", b"secret")
    assert ("sent", b"secret") in calls
    assert "secret" not in repr(calls[0])
    with pytest.raises(ProvisionError):
        upload_secret(container, "../password", b"secret")
    repos = [SimpleNamespace(repository="https://github.com/OCA/web.git"), SimpleNamespace(repository="https://gitlab.com/OCA/contract.git")]
    config = render_odoo_config(b"[options]\nadmin_passwd = master\n", b"database-secret", "project-postgres", repos, "19.0", "public-v1")
    assert b"db_host = project-postgres" in config
    assert b"/mnt/extra-addons/public/19.0/oca,/mnt/extra-addons/public/19.0/oca/web,/mnt/extra-addons/public/19.0/oca/contract" in config
    legacy = render_odoo_config(b"[options]\n", b"database-secret", "project-postgres", repos, "19.0", "legacy")
    assert b"/mnt/extra-addons/repo0,/mnt/extra-addons/repo1" in legacy
    sso_config = render_odoo_config(b"[options]\nserver_wide_modules = base,web\n", b"database-secret", "project-postgres", repos, "19.0", "legacy", enable_sso=True)
    assert b"/mnt/extra-addons" in sso_config
    assert b"server_wide_modules = base,web,omanager_sso" in sso_config
    assert sso_config.count(b"server_wide_modules") == 1


def test_sso_addon_is_packed_into_managed_addons(tmp_path: Path) -> None:
    archive_path = tmp_path / "omanager-sso.tar"
    create_sso_addon_archive(archive_path)
    with tarfile.open(archive_path) as archive:
        assert "omanager_sso/__manifest__.py" in archive.getnames()
        assert "omanager_sso/controllers/main.py" in archive.getnames()


def test_odoo_restart_restores_tmpfs_secrets_after_restart(monkeypatch: pytest.MonkeyPatch) -> None:
    events = []

    class Container:
        def restart(self, timeout):
            events.append(("restart", timeout))

    def upload(_container, name, content):
        events.append(("upload", name, content))

    monkeypatch.setattr("app.provisioner.upload_secret", upload)
    monkeypatch.setattr("app.provisioner.wait_healthy", lambda _container, label: events.append(("healthy", label)))

    restart_odoo_with_secrets(Container(), b"signing-key", b"odoo-config")

    assert events == [
        ("restart", 15),
        ("upload", "sso-secret", b"signing-key"),
        ("upload", "odoo.conf", b"odoo-config"),
        ("healthy", "Odoo con acceso seguro"),
    ]


def test_clones_use_validated_public_url_without_shell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))

    monkeypatch.setattr("app.provisioner.subprocess.run", run)
    monkeypatch.setattr("app.provisioner.socket.getaddrinfo", lambda *args, **kwargs: [(2, 1, 6, "", ("8.8.8.8", 443))])
    clone_repositories([SimpleNamespace(repository="https://gitlab.com/OCA/web.git", branch="19.0")], tmp_path, "19.0", "public-v1")
    args, kwargs = calls[0]
    assert args[args.index("--") + 1] == "https://gitlab.com/OCA/web.git"
    assert "--depth=1" not in args
    assert any(arg.startswith("http.proxy=http://127.0.0.1:") for arg in args)
    assert args[-1] == str(tmp_path / "public/19.0/oca/web")
    assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert kwargs.get("shell") is not True
    with pytest.raises(ProvisionError):
        clone_repositories([SimpleNamespace(repository="../evil", branch="19.0")], tmp_path, "19.0", "public-v1")


def test_dns_rejects_private_or_mixed_addresses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.provisioner.socket.getaddrinfo", lambda *args, **kwargs: [
        (2, 1, 6, "", ("8.8.8.8", 443)),
        (2, 1, 6, "", ("127.0.0.1", 443)),
    ])
    with pytest.raises(ProvisionError):
        public_addresses("https://example.com/org/repo")


def test_proxy_denies_other_destinations(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    monkeypatch.setattr("app.provisioner.socket.getaddrinfo", lambda *args, **kwargs: [(2, 1, 6, "", ("8.8.8.8", 443))])
    with public_git_proxy("https://example.com/org/repo") as port:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
            connection.settimeout(3)
            connection.connect(("127.0.0.1", port))
            connection.sendall(b"CONNECT 127.0.0.1:5432 HTTP/1.1\r\n\r\n")
            assert b"403 Forbidden" in connection.recv(1024)


def test_proxy_relays_only_the_approved_destination(monkeypatch: pytest.MonkeyPatch) -> None:
    import ipaddress
    import socket
    import threading

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as target:
        target.bind(("127.0.0.1", 0))
        target.listen()
        port = target.getsockname()[1]
        monkeypatch.setattr("app.provisioner.public_addresses", lambda _: ("example.com", port, [ipaddress.ip_address("127.0.0.1")]))

        def respond():
            with target.accept()[0] as connection:
                assert connection.recv(4) == b"ping"
                connection.sendall(b"pong")

        thread = threading.Thread(target=respond)
        thread.start()
        with public_git_proxy("https://example.com/org/repo") as proxy:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
                connection.settimeout(3)
                connection.connect(("127.0.0.1", proxy))
                connection.sendall(f"CONNECT example.com:{port} HTTP/1.1\r\n\r\n".encode())
                assert b"200 Connection Established" in connection.recv(1024)
                connection.sendall(b"ping")
                assert connection.recv(4) == b"pong"
        thread.join(timeout=3)
        assert not thread.is_alive()


def test_addons_archive_rejects_symlinks(tmp_path: Path) -> None:
    clone = tmp_path / "public/19.0/oca/web"
    clone.mkdir(parents=True)
    (clone / "module.py").write_text("ok")
    (clone / ".git").mkdir()
    (clone / ".git" / "config").write_text("not copied")
    archive = tmp_path / "addons.tar"
    create_addons_archive([clone], archive, tmp_path, include_git=True)
    with tarfile.open(archive) as tar:
        assert "public/19.0/oca/web/module.py" in tar.getnames()
        assert "public/19.0/oca/web/.git/config" in tar.getnames()
        assert "public/19.0/oca" in tar.getnames()
    (clone / "link").symlink_to("/etc")
    with pytest.raises(ProvisionError):
        create_addons_archive([clone], archive, tmp_path, include_git=True)


def test_container_identity_requires_deployment_and_role() -> None:
    deployment_id = uuid4()
    container = SimpleNamespace(attrs={"Config": {"Labels": {"org.omanager.deployment": str(deployment_id), "org.omanager.role": "odoo"}}})
    client = SimpleNamespace(containers=SimpleNamespace(get=lambda _: container))
    assert get_owned_container(client, "id", deployment_id, "odoo") is container
    with pytest.raises(ProvisionError):
        get_owned_container(client, "id", deployment_id, "postgres")


def test_database_inventory_uses_fixed_postgres_query_and_decodes_names() -> None:
    calls = []

    class Container:
        def exec_run(self, command, demux):
            calls.append((command, demux))
            return 0, (b"cHJvZHVjdGlvbg==\n", b"")

    assert list_project_databases(Container()) == ["production"]
    assert calls[0][0][0:6] == ["psql", "-X", "-w", "-U", "odoo", "-d"]
    assert "pg_database" in calls[0][0][-1]
    assert "DROP" not in calls[0][0][-1]


def test_database_user_inventory_is_active_internal_only() -> None:
    calls = []
    users = json.dumps([8, "Support User", "support@example.com"]).encode()

    class Container:
        def exec_run(self, command, demux):
            calls.append(command)
            if command[command.index("-d") + 1] == "postgres":
                return 0, (base64.b64encode(b"production") + b"\n", b"")
            return 0, (base64.b64encode(users) + b"\n", b"")

    assert list_project_database_users(Container(), "production") == [
        {"id": 8, "name": "Support User", "login": "support@example.com"},
    ]
    user_query = calls[-1][-1]
    assert "u.active AND NOT u.share AND u.id > 1" in user_query
    assert "password" not in user_query
    assert calls[-1][calls[-1].index("-d") + 1] == "production"
    with pytest.raises(ProvisionError):
        list_project_database_users(Container(), "--help")


def test_database_creation_uses_encrypted_payload_and_fixed_odoo_request() -> None:
    assert '"phone": ""' in ODOO_DATABASE_CREATE_SCRIPT
    assert '"demo":' not in ODOO_DATABASE_CREATE_SCRIPT
    encryption_key = Fernet.generate_key()
    cipher = Fernet(encryption_key)
    admin_password = "a-secret-initial-password"
    payload = {"name": "production", "admin_email": "admin@example.com", "admin_password": admin_password}
    operation = DatabaseOperation(
        kind="create",
        database_name="production",
        encrypted_payload=cipher.encrypt(json.dumps(payload).encode()),
    )
    deployment = Deployment(
        encrypted_config=cipher.encrypt(b"[options]\nadmin_passwd = master-secret\n"),
    )
    transferred = []
    created = [False]
    execution_commands = []

    class Socket:
        def settimeout(self, _timeout):
            pass

        def sendall(self, value):
            transferred.append(value)

        def shutdown(self, _mode):
            pass

        def recv(self, _size):
            return b""

    class Stream:
        _sock = Socket()
        _response = SimpleNamespace(close=lambda: None)

        def close(self):
            pass

    class DockerApi:
        def exec_create(self, _identifier, command, stdin):
            execution_commands.append(command)
            assert stdin is True
            return {"Id": "upload"}

        def exec_start(self, _identifier, socket):
            assert socket is True
            return Stream()

        def exec_inspect(self, _identifier):
            return {"ExitCode": 0}

    class Postgres:
        def exec_run(self, command, demux):
            assert demux is True
            if command[-1].startswith("SELECT replace("):
                output = base64.b64encode(b"production") + b"\n" if created[0] else b""
            else:
                output = b"installed\n"
            return 0, (output, b"")

    class Odoo:
        id = "odoo-container"
        client = SimpleNamespace(api=DockerApi())

        def exec_run(self, command, demux):
            execution_commands.append(command)
            assert demux is True
            created[0] = True
            return 0, (b"", b"")

    result = create_project_database(Postgres(), Odoo(), deployment, operation, cipher)

    assert result == ["production"]
    assert len(execution_commands) == 2
    assert execution_commands[1] == ["python3", "-c", ODOO_DATABASE_CREATE_SCRIPT]
    assert admin_password not in repr(execution_commands)
    assert b"admin_password" in transferred[0]
    assert admin_password.encode() in transferred[0]
