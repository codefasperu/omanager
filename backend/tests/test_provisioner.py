import tarfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.provisioner import ProvisionError, clone_repositories, create_addons_archive, get_owned_container, public_addresses, public_git_proxy, render_odoo_config, upload_secret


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
