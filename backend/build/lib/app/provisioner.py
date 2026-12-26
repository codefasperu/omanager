import base64
import configparser
import json
import logging
import ipaddress
import os
import re
import secrets
import socket
import socketserver
import subprocess
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from select import select as select_sockets
from urllib.parse import urlsplit
from uuid import UUID

import docker
from cryptography.fernet import Fernet, InvalidToken
from docker.errors import DockerException, NotFound
from sqlalchemy import URL, create_engine, select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.models import DatabaseOperation, Deployment
from app.repository_urls import normalize_repository, repository_path
from app.schemas import DatabaseCreateRequest

logger = logging.getLogger("omanager.provisioner")
LABEL_DEPLOYMENT = "org.omanager.deployment"
LABEL_ROLE = "org.omanager.role"
WAIT_PASSWORD = "while [ ! -s /run/omanager/password ]; do sleep 1; done; exec docker-entrypoint.sh postgres"
WAIT_CONFIG = "while [ ! -s /run/omanager/odoo.conf ] || [ ! -s /run/omanager/sso-secret ]; do sleep 1; done; exec /entrypoint.sh odoo"
HEALTH_INTERVAL = 5_000_000_000
HEALTH_TIMEOUT = 4_000_000_000
MAX_ADDON_BYTES = 300 * 1024 * 1024
MAX_ADDON_FILES = 40000
DATABASE_LIST_QUERY = (
    "SELECT replace(encode(convert_to(datname, 'UTF8'), 'base64'), chr(10), '') "
    "FROM pg_database WHERE datallowconn AND NOT datistemplate "
    "AND datname <> 'postgres' ORDER BY datname"
)
DATABASE_BASE_QUERY = "SELECT state FROM ir_module_module WHERE name = 'base'"
DATABASE_USERS_QUERY = (
    "SELECT replace(encode(convert_to(json_build_array(u.id, p.name, u.login)::text, 'UTF8'), 'base64'), chr(10), '') "
    "FROM res_users u JOIN res_partner p ON p.id = u.partner_id "
    "WHERE u.active AND NOT u.share AND u.id > 1 "
    "ORDER BY p.name, u.id LIMIT 500"
)
SSO_BRIDGE_VERSION = 2
ODOO_DATABASE_CREATE_SCRIPT = r"""
import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

request_path = pathlib.Path("/run/omanager/database-operation.json")
try:
    payload = json.loads(request_path.read_text(encoding="utf-8"))
    form = urllib.parse.urlencode({
        "master_pwd": payload["master_password"],
        "name": payload["name"],
        "lang": "es_ES",
        "password": payload["admin_password"],
        "login": payload["admin_email"],
        "country_code": "PE",
        "phone": "",
    }).encode("utf-8")
    request = urllib.request.Request(
        "http://127.0.0.1:8069/web/database/create",
        data=form,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            response.read()
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
        sys.exit(2)
finally:
    request_path.unlink(missing_ok=True)
"""


class ProvisionError(Exception):
    pass


def set_stage(db: Session, deployment: Deployment, stage: str, status: str | None = None) -> None:
    deployment.stage = stage
    if status is not None:
        deployment.status = status
    db.commit()


def upload_secret(container, filename: str, content: bytes) -> None:
    if filename not in {"password", "odoo.conf", "database-operation.json", "sso-secret"}:
        raise ProvisionError("Nombre de archivo de configuración no permitido")
    command = ["sh", "-c", f"umask 077; cat > /run/omanager/.{filename}.tmp && chmod 400 /run/omanager/.{filename}.tmp && mv /run/omanager/.{filename}.tmp /run/omanager/{filename}"]
    api = container.client.api
    execution = api.exec_create(container.id, command, stdin=True)
    stream = api.exec_start(execution["Id"], socket=True)
    try:
        connection = stream._sock
        connection.settimeout(15)
        connection.sendall(content)
        connection.shutdown(socket.SHUT_WR)
        while connection.recv(4096):
            pass
    finally:
        stream._response.close()
        stream.close()
    if api.exec_inspect(execution["Id"])["ExitCode"] != 0:
        raise ProvisionError("No se pudo entregar la configuración al contenedor")


def get_owned_container(client, identifier: str, deployment_id: UUID, role: str):
    container = client.containers.get(identifier)
    labels = container.attrs.get("Config", {}).get("Labels") or {}
    if labels.get(LABEL_DEPLOYMENT) != str(deployment_id) or labels.get(LABEL_ROLE) != role:
        raise ProvisionError("La identidad de un contenedor no coincide con el proyecto")
    return container


def addon_paths(repositories, version: str, layout: str) -> list[str]:
    if layout == "legacy":
        return [f"repo{index}" for index, _ in enumerate(repositories)]
    if layout != "public-v1" or not re.fullmatch(r"[0-9]{1,2}\.0", version):
        raise ProvisionError("La estructura de addons del proyecto no es válida")
    try:
        paths = [repository_path(repo.repository) for repo in repositories]
    except ValueError:
        raise ProvisionError("La URL de un repositorio no es válida") from None
    for index, path in enumerate(paths):
        for other in paths[:index]:
            if path == other or path in other.parents or other in path.parents:
                raise ProvisionError("Dos repositorios comparten una carpeta de destino")
    return [f"public/{version}/{path}" for path in paths]


def public_addresses(url: str) -> tuple[str, int, list[ipaddress.IPv4Address | ipaddress.IPv6Address]]:
    parsed = urlsplit(url)
    hostname = parsed.hostname
    if hostname is None:
        raise ProvisionError("El servidor del repositorio no es válido")
    port = parsed.port or 443
    try:
        records = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise ProvisionError("No se pudo resolver el servidor del repositorio") from None
    addresses = []
    for record in records:
        address = ipaddress.ip_address(record[4][0])
        mapped = getattr(address, "ipv4_mapped", None)
        if (
            not address.is_global or address.is_multicast or mapped is not None
            or (address.version == 6 and (
                address in ipaddress.ip_network("64:ff9b::/96")
                or address in ipaddress.ip_network("2002::/16")
                or address in ipaddress.ip_network("2001::/32")
            ))
        ):
            raise ProvisionError("El servidor del repositorio debe resolver solo a direcciones públicas")
        if address not in addresses:
            addresses.append(address)
    if not addresses:
        raise ProvisionError("El servidor del repositorio no tiene direcciones disponibles")
    addresses.sort(key=lambda address: address.version)
    return hostname, port, addresses


@contextmanager
def public_git_proxy(url: str):
    hostname, port, addresses = public_addresses(url)
    authority = f"{hostname}:{port}"

    class Tunnel(socketserver.BaseRequestHandler):
        def handle(self) -> None:
            self.request.settimeout(15)
            data = b""
            try:
                while b"\r\n\r\n" not in data and len(data) < 8192:
                    chunk = self.request.recv(4096)
                    if not chunk:
                        return
                    data += chunk
                header, remainder = data.split(b"\r\n\r\n", 1)
                request_line = header.split(b"\r\n", 1)[0].decode("ascii").split()
                if len(request_line) != 3 or request_line[0] != "CONNECT" or request_line[1].lower() != authority:
                    self.request.sendall(b"HTTP/1.1 403 Forbidden\r\n\r\n")
                    return
                upstream = None
                for address in addresses:
                    candidate = socket.socket(socket.AF_INET if address.version == 4 else socket.AF_INET6, socket.SOCK_STREAM)
                    candidate.settimeout(8)
                    try:
                        candidate.connect((str(address), port))
                    except OSError:
                        candidate.close()
                        continue
                    upstream = candidate
                    break
                if upstream is None:
                    self.request.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                    return
                with upstream:
                    self.request.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                    if remainder:
                        upstream.sendall(remainder)
                    while True:
                        ready, _, _ = select_sockets([self.request, upstream], [], [], 30)
                        if not ready:
                            return
                        for source in ready:
                            chunk = source.recv(65536)
                            if not chunk:
                                return
                            (upstream if source is self.request else self.request).sendall(chunk)
            except (OSError, UnicodeDecodeError, ValueError):
                logger.warning("Se interrumpió la conexión al servidor Git")

    class Proxy(socketserver.ThreadingTCPServer):
        daemon_threads = True

    with Proxy(("127.0.0.1", 0), Tunnel) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_address[1]
        finally:
            server.shutdown()
            thread.join()


def clone_repositories(repositories, destination: Path, version: str, layout: str) -> list[Path]:
    clones: list[Path] = []
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(destination),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "/bin/false",
    }
    paths = addon_paths(repositories, version, layout)
    for repo, path in zip(repositories, paths, strict=True):
        try:
            url = normalize_repository(repo.repository)
        except ValueError:
            raise ProvisionError("La URL de un repositorio no es válida") from None
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with public_git_proxy(url) as proxy_port:
                subprocess.run(
                    ["git", "-c", "credential.helper=", "-c", f"http.proxy=http://127.0.0.1:{proxy_port}",
                     "-c", "http.followRedirects=false", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always",
                     "clone", "--single-branch", "--no-recurse-submodules", "--branch", repo.branch,
                     "--", url, str(target)],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, env=env,
                )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise ProvisionError("No se pudo clonar un repositorio; verifica que sea público y que exista la rama") from None
        clones.append(target)
    return clones


def create_addons_archive(clones: list[Path], destination: Path, root: Path, include_git: bool) -> None:
    total_bytes = 0
    total_files = 0
    included_parents: set[Path] = set()
    with tarfile.open(destination, mode="w") as archive:
        for clone in clones:
            relative = clone.relative_to(root)
            for parent in reversed(relative.parents):
                if parent == Path(".") or parent in included_parents:
                    continue
                entry = tarfile.TarInfo(str(parent))
                entry.type = tarfile.DIRTYPE
                entry.mode = 0o755
                archive.addfile(entry)
                included_parents.add(parent)
            archive.add(clone, arcname=str(relative), recursive=False)
            for current, dirs, files in os.walk(clone, followlinks=False):
                if not include_git:
                    dirs[:] = [item for item in dirs if item != ".git"]
                for name in sorted(dirs + files):
                    path = Path(current) / name
                    if path.is_symlink() or not (path.is_dir() or path.is_file()):
                        raise ProvisionError("El repositorio contiene enlaces o archivos no admitidos")
                    total_files += 1
                    if path.is_file():
                        total_bytes += path.stat().st_size
                    if total_bytes > MAX_ADDON_BYTES or total_files > MAX_ADDON_FILES:
                        raise ProvisionError("Los repositorios exceden el límite de tamaño o archivos")
                    archive.add(path, arcname=str(relative / path.relative_to(clone)), recursive=False)


def existing_image_or_pull(client, repository: str, tag: str) -> None:
    try:
        client.images.get(f"{repository}:{tag}")
    except NotFound:
        client.images.pull(repository, tag=tag)


def create_volume(client, name: str, labels: dict[str, str]):
    try:
        client.volumes.get(name)
    except NotFound:
        return client.volumes.create(name=name, labels=labels)
    raise ProvisionError("Ya existe un volumen con el nombre reservado para este despliegue")


def wait_healthy(container, label: str, timeout: int = 180) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        container.reload()
        state = container.attrs["State"]
        if not state["Running"]:
            raise ProvisionError(f"{label} se detuvo durante el inicio")
        health = state.get("Health", {}).get("Status")
        if health == "healthy":
            return
        if health == "unhealthy":
            raise ProvisionError(f"{label} no alcanzó el estado saludable")
        time.sleep(2)
    raise ProvisionError(f"Se agotó el tiempo de inicio de {label}")


def restart_odoo_with_secrets(container, signing_key: bytes, config: bytes) -> None:
    container.restart(timeout=15)
    upload_secret(container, "sso-secret", signing_key)
    upload_secret(container, "odoo.conf", config)
    wait_healthy(container, "Odoo con acceso seguro")


def render_odoo_config(
    config: bytes,
    db_password: bytes,
    postgres_name: str,
    repositories,
    version: str,
    layout: str,
    enable_sso: bool = False,
) -> bytes:
    config_text = config.decode("utf-8")
    paths = ["/usr/lib/python3/dist-packages/odoo/addons"]
    if enable_sso:
        paths.append("/mnt/extra-addons")
    for path in addon_paths(repositories, version, layout):
        if layout == "public-v1":
            parent = f"/mnt/extra-addons/{Path(path).parent}"
            if parent not in paths:
                paths.append(parent)
        paths.append(f"/mnt/extra-addons/{path}")
    suffix = (
        f"\ndb_host = {postgres_name}\ndb_port = 5432\ndb_user = odoo\n"
        f"db_password = {db_password.decode('ascii')}\n"
        "data_dir = /var/lib/odoo\nhttp_port = 8069\nhttp_interface = 0.0.0.0\n"
        f"addons_path = {','.join(paths)}\n"
    )
    if enable_sso:
        parser = configparser.ConfigParser(interpolation=None)
        parser.read_string(config_text)
        configured_modules = parser.get("options", "server_wide_modules", fallback="base,web")
        modules = list(dict.fromkeys(item.strip() for item in configured_modules.split(",") if item.strip()))
        if "base" not in modules:
            modules.insert(0, "base")
        if "web" not in modules:
            modules.append("web")
        if "omanager_sso" not in modules:
            modules.append("omanager_sso")
        suffix += f"server_wide_modules = {','.join(modules)}\n"
        config_text = re.sub(r"(?im)^\s*server_wide_modules\s*=.*(?:\r?\n|$)", "", config_text)
    return config_text.encode("utf-8") + suffix.encode("utf-8")


def create_sso_addon_archive(destination: Path) -> None:
    addon_root = Path(__file__).parent / "odoo_addons" / "omanager_sso"
    with tarfile.open(destination, mode="w") as archive:
        for path in sorted(addon_root.rglob("*")):
            if "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            if path.is_symlink() or not (path.is_dir() or path.is_file()):
                raise ProvisionError("El complemento interno de acceso contiene archivos no admitidos")
            archive.add(path, arcname=str(Path("omanager_sso") / path.relative_to(addon_root)), recursive=False)


def provision(db: Session, client, deployment: Deployment, cipher: Fernet) -> None:
    project = deployment.project
    labels = {LABEL_DEPLOYMENT: str(deployment.id), "org.omanager.project": str(project.id)}
    prefix = f"omanager-{deployment.id.hex}"
    postgres_name = f"{prefix}-postgres"
    config = cipher.decrypt(deployment.encrypted_config)
    password = cipher.decrypt(deployment.encrypted_db_password)

    with tempfile.TemporaryDirectory(dir="/workspace", prefix="repos-") as temp_dir:
        temporary = Path(temp_dir)
        set_stage(db, deployment, "Clonando repositorios públicos")
        clones = clone_repositories(project.repositories, temporary, project.odoo_version, deployment.addons_layout)
        addons_archive = temporary / "addons.tar"
        create_addons_archive(clones, addons_archive, temporary, deployment.addons_layout == "public-v1")
        sso_archive = temporary / "omanager-sso.tar"
        create_sso_addon_archive(sso_archive)
        with tarfile.open(sso_archive, mode="r") as internal_archive, tarfile.open(addons_archive, mode="a") as archive:
            for member in internal_archive.getmembers():
                archive.addfile(member, internal_archive.extractfile(member) if member.isfile() else None)
        set_stage(db, deployment, "Preparando imágenes de Odoo y PostgreSQL")
        existing_image_or_pull(client, "odoo", "19.0")
        existing_image_or_pull(client, "postgres", "16-alpine")

        set_stage(db, deployment, "Creando red y almacenamiento")
        network = client.networks.create(f"{prefix}-network", driver="bridge", labels=labels)
        deployment.network_id = network.id
        db.commit()
        for field, role in (("postgres_volume", "postgres-data"), ("odoo_volume", "odoo-data"), ("addons_volume", "addons")):
            name = f"{prefix}-{role}"
            create_volume(client, name, {**labels, LABEL_ROLE: role})
            setattr(deployment, field, name)
            db.commit()

        set_stage(db, deployment, "Iniciando PostgreSQL")
        postgres = client.containers.create(
            "postgres:16-alpine", name=postgres_name,
            labels={**labels, LABEL_ROLE: "postgres"},
            environment={"POSTGRES_USER": "odoo", "POSTGRES_DB": "postgres", "POSTGRES_PASSWORD_FILE": "/run/omanager/password"},
            entrypoint=["/bin/sh", "-c", WAIT_PASSWORD], network=network.name,
            volumes={deployment.postgres_volume: {"bind": "/var/lib/postgresql/data", "mode": "rw"}},
            tmpfs={"/run/omanager": "rw,noexec,nosuid,nodev,size=1m,mode=0755"},
            restart_policy={"Name": "unless-stopped"},
            healthcheck={"test": ["CMD-SHELL", "pg_isready -U odoo -d postgres"], "interval": HEALTH_INTERVAL, "timeout": HEALTH_TIMEOUT, "retries": 30},
            detach=True,
        )
        deployment.postgres_container_id = postgres.id
        db.commit()
        postgres.start()
        upload_secret(postgres, "password", password)
        wait_healthy(postgres, "PostgreSQL")

        set_stage(db, deployment, "Iniciando Odoo")
        odoo = client.containers.create(
            "odoo:19.0", name=f"{prefix}-odoo", labels={**labels, LABEL_ROLE: "odoo"},
            environment={"ODOO_RC": "/run/omanager/odoo.conf"},
            entrypoint=["/bin/sh", "-c", WAIT_CONFIG], network=network.name,
            ports={"8069/tcp": ("127.0.0.1", deployment.port)},
            volumes={
                deployment.odoo_volume: {"bind": "/var/lib/odoo", "mode": "rw"},
                deployment.addons_volume: {"bind": "/mnt/extra-addons", "mode": "rw"},
            },
            tmpfs={"/run/omanager": "rw,noexec,nosuid,nodev,size=1m,mode=0700,uid=100,gid=101"},
            restart_policy={"Name": "unless-stopped"},
            healthcheck={
                "test": ["CMD", "python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8069/web/login', timeout=3).read()"],
                "interval": HEALTH_INTERVAL, "timeout": HEALTH_TIMEOUT, "start_period": 30_000_000_000, "retries": 30,
            },
            detach=True,
        )
        deployment.odoo_container_id = odoo.id
        db.commit()
        odoo.start()
        with addons_archive.open("rb") as archive:
            if not odoo.put_archive("/mnt/extra-addons", archive):
                raise ProvisionError("No se pudieron instalar los addons públicos")
        if deployment.encrypted_sso_secret is None:
            deployment.encrypted_sso_secret = cipher.encrypt(secrets.token_bytes(32))
            db.commit()
        upload_secret(odoo, "sso-secret", cipher.decrypt(deployment.encrypted_sso_secret))
        upload_secret(
            odoo,
            "odoo.conf",
            render_odoo_config(
                config,
                password,
                postgres_name,
                project.repositories,
                project.odoo_version,
                deployment.addons_layout,
                enable_sso=True,
            ),
        )
        wait_healthy(odoo, "Odoo")
        deployment.sso_bridge_version = SSO_BRIDGE_VERSION
        deployment.sso_bridge_status = "ready"
        deployment.sso_bridge_error = None
        set_stage(db, deployment, "Odoo disponible", "ready")


def restore_secrets(db: Session, client, deployment: Deployment, cipher: Fernet, starts: dict[str, str]) -> None:
    if not deployment.postgres_container_id or not deployment.odoo_container_id:
        raise ProvisionError("Faltan identificadores de contenedores")
    postgres = get_owned_container(client, deployment.postgres_container_id, deployment.id, "postgres")
    odoo = get_owned_container(client, deployment.odoo_container_id, deployment.id, "odoo")
    password = cipher.decrypt(deployment.encrypted_db_password)
    changed = False
    for container, role in ((postgres, "postgres"), (odoo, "odoo")):
        if not container.attrs["State"]["Running"]:
            continue
        started = container.attrs["State"]["StartedAt"]
        if starts.get(container.id) == started:
            continue
        if role == "postgres":
            upload_secret(container, "password", password)
        else:
            config = cipher.decrypt(deployment.encrypted_config)
            content = render_odoo_config(
                config,
                password,
                postgres.name,
                deployment.project.repositories,
                deployment.project.odoo_version,
                deployment.addons_layout,
                enable_sso=deployment.sso_bridge_status == "ready",
            )
            upload_secret(container, "odoo.conf", content)
            if deployment.sso_bridge_status == "ready" and deployment.encrypted_sso_secret:
                upload_secret(container, "sso-secret", cipher.decrypt(deployment.encrypted_sso_secret))
        starts[container.id] = started
        changed = True
    healthy = all(
        container.attrs["State"]["Running"] and container.attrs["State"].get("Health", {}).get("Status") == "healthy"
        for container in (postgres, odoo)
    )
    if deployment.status == "stopped" and healthy and not changed:
        set_stage(db, deployment, "Odoo disponible", "ready")
    elif deployment.status == "ready" and (changed or not healthy):
        set_stage(db, deployment, "Comprobando el estado de Odoo y PostgreSQL", "stopped")


def ensure_sso_bridge(db: Session, client, deployment: Deployment, cipher: Fernet, starts: dict[str, str]) -> None:
    if deployment.sso_bridge_status == "failed":
        return
    if deployment.sso_bridge_status == "ready" and deployment.sso_bridge_version >= SSO_BRIDGE_VERSION:
        return
    if deployment.sso_bridge_status not in {"pending", "ready"}:
        return
    deployment.sso_bridge_status = "pending"
    db.commit()
    if not deployment.odoo_container_id or not deployment.postgres_container_id or not deployment.addons_volume:
        raise ProvisionError("Faltan recursos para habilitar el acceso seguro")
    set_stage(db, deployment, "Instalando acceso seguro a Odoo", "running")
    odoo = get_owned_container(client, deployment.odoo_container_id, deployment.id, "odoo")
    postgres = get_owned_container(client, deployment.postgres_container_id, deployment.id, "postgres")
    if not odoo.attrs["State"]["Running"]:
        raise ProvisionError("Odoo no está en ejecución para habilitar el acceso seguro")
    if deployment.encrypted_sso_secret is None:
        deployment.encrypted_sso_secret = cipher.encrypt(secrets.token_bytes(32))
        db.commit()

    with tempfile.TemporaryDirectory(dir="/workspace", prefix="sso-") as temporary:
        addon_archive = Path(temporary) / "omanager-sso.tar"
        create_sso_addon_archive(addon_archive)
        with addon_archive.open("rb") as archive:
            if not odoo.put_archive("/mnt/extra-addons", archive):
                raise ProvisionError("No se pudo instalar el complemento de acceso seguro")

    config = cipher.decrypt(deployment.encrypted_config)
    password = cipher.decrypt(deployment.encrypted_db_password)
    content = render_odoo_config(
        config,
        password,
        postgres.name,
        deployment.project.repositories,
        deployment.project.odoo_version,
        deployment.addons_layout,
        enable_sso=True,
    )
    restart_odoo_with_secrets(odoo, cipher.decrypt(deployment.encrypted_sso_secret), content)
    deployment.sso_bridge_status = "ready"
    deployment.sso_bridge_version = SSO_BRIDGE_VERSION
    deployment.sso_bridge_error = None
    starts[odoo.id] = odoo.attrs["State"]["StartedAt"]
    set_stage(db, deployment, "Odoo disponible", "ready")


def container_exec_output(container, command: list[str]) -> bytes:
    exit_code, output = container.exec_run(command, demux=True)
    stdout = output[0] if isinstance(output, tuple) else output
    if exit_code != 0:
        raise ProvisionError("No se pudo consultar la base de datos del proyecto")
    return stdout or b""


def list_project_databases(postgres) -> list[str]:
    output = container_exec_output(
        postgres,
        ["psql", "-X", "-w", "-U", "odoo", "-d", "postgres", "-At", "-v", "ON_ERROR_STOP=1", "-c", DATABASE_LIST_QUERY],
    )
    databases = []
    try:
        for line in output.decode("ascii").splitlines():
            if line:
                databases.append(base64.b64decode(line, validate=True).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ProvisionError("PostgreSQL devolvió un inventario de bases no válido") from None
    return databases


def list_project_database_users(postgres, database_name: str) -> list[dict[str, int | str]]:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}", database_name):
        raise ProvisionError("El nombre de la base no es válido")
    if database_name not in list_project_databases(postgres):
        raise ProvisionError("La base seleccionada ya no está disponible")
    output = container_exec_output(
        postgres,
        ["psql", "-X", "-w", "-U", "odoo", "-d", database_name, "-At", "-v", "ON_ERROR_STOP=1", "-c", DATABASE_USERS_QUERY],
    )
    users = []
    try:
        for line in output.decode("ascii").splitlines():
            if not line:
                continue
            user_id, name, login = json.loads(base64.b64decode(line, validate=True))
            if type(user_id) is not int or not isinstance(name, str) or not isinstance(login, str):
                raise ValueError
            users.append({"id": user_id, "name": name, "login": login})
    except (UnicodeDecodeError, ValueError, TypeError):
        raise ProvisionError("PostgreSQL devolvió un listado de usuarios no válido") from None
    return users


def database_has_odoo_base(postgres, database_name: str) -> bool:
    output = container_exec_output(
        postgres,
        ["psql", "-X", "-w", "-U", "odoo", "-d", database_name, "-At", "-v", "ON_ERROR_STOP=1", "-c", DATABASE_BASE_QUERY],
    )
    return output.decode("ascii", errors="replace").strip() == "installed"


def master_password_from_config(encrypted_config: bytes, cipher: Fernet) -> str:
    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read_string(cipher.decrypt(encrypted_config).decode("utf-8"))
        password = parser.get("options", "admin_passwd")
    except (configparser.Error, InvalidToken, UnicodeDecodeError):
        raise ProvisionError("No se pudo recuperar de forma segura la configuración de Odoo") from None
    if not password:
        raise ProvisionError("La instancia no tiene una contraseña maestra de Odoo configurada")
    return password


def create_project_database(postgres, odoo, deployment: Deployment, operation: DatabaseOperation, cipher: Fernet) -> list[str]:
    if not operation.encrypted_payload or not operation.database_name:
        raise ProvisionError("La solicitud de creación de base está incompleta")
    try:
        payload = json.loads(cipher.decrypt(operation.encrypted_payload))
        request = DatabaseCreateRequest.model_validate(payload)
    except (InvalidToken, ValueError, TypeError):
        raise ProvisionError("No se pudo validar de forma segura la solicitud de creación") from None
    if request.name != operation.database_name:
        raise ProvisionError("El nombre de la base no coincide con la solicitud")

    databases = list_project_databases(postgres)
    if request.name in databases:
        raise ProvisionError("Ya existe una base de datos con ese nombre")

    odoo_payload = {
        "name": request.name,
        "admin_email": str(request.admin_email),
        "admin_password": request.admin_password.get_secret_value(),
        "master_password": master_password_from_config(deployment.encrypted_config, cipher),
    }
    upload_secret(odoo, "database-operation.json", json.dumps(odoo_payload).encode("utf-8"))
    odoo.exec_run(["python3", "-c", ODOO_DATABASE_CREATE_SCRIPT], demux=True)

    databases = list_project_databases(postgres)
    if request.name not in databases:
        raise ProvisionError("Odoo no pudo crear la base; revisa la configuración y vuelve a intentarlo")
    try:
        initialized = database_has_odoo_base(postgres, request.name)
    except ProvisionError:
        raise ProvisionError("La base quedó parcialmente inicializada; no se eliminó automáticamente") from None
    if not initialized:
        raise ProvisionError("La base quedó parcialmente inicializada; no se eliminó automáticamente")
    return databases


def process_database_operation(db: Session, client, cipher: Fernet, operation: DatabaseOperation) -> None:
    operation.status = "running"
    db.commit()
    try:
        deployment = db.get(Deployment, operation.deployment_id)
        if (
            deployment is None or deployment.status != "ready"
            or not deployment.postgres_container_id or not deployment.odoo_container_id
        ):
            raise ProvisionError("La instancia del proyecto no está disponible")
        postgres = get_owned_container(client, deployment.postgres_container_id, deployment.id, "postgres")
        odoo = get_owned_container(client, deployment.odoo_container_id, deployment.id, "odoo")
        if not all(container.attrs.get("State", {}).get("Running") for container in (postgres, odoo)):
            raise ProvisionError("Los servicios del proyecto no están en ejecución")
        if operation.kind == "list":
            operation.result = list_project_databases(postgres)
        elif operation.kind == "users" and operation.database_name:
            users = list_project_database_users(postgres, operation.database_name)
            operation.encrypted_result = cipher.encrypt(json.dumps(users).encode("utf-8"))
            operation.result = None
        elif operation.kind == "create":
            operation.result = create_project_database(postgres, odoo, deployment, operation, cipher)
        else:
            raise ProvisionError("Tipo de operación de base no permitido")
        operation.status = "completed"
        operation.error = None
    except (DockerException, ProvisionError, InvalidToken, OSError, ValueError, TypeError, KeyError) as exc:
        logger.error("Falló la operación de base %s (%s)", operation.id, type(exc).__name__)
        operation.status = "failed"
        operation.error = str(exc) if isinstance(exc, ProvisionError) else "No se pudo completar la operación de base"
    operation.encrypted_payload = None
    db.commit()


def run_worker() -> None:
    url = URL.create(
        "postgresql+psycopg", username=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
        host="postgres", port=5432, database=os.environ["POSTGRES_DB"],
    )
    engine = create_engine(url, pool_pre_ping=True)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    cipher = Fernet(os.environ["SECRETS_ENCRYPTION_KEY"].encode("ascii"))
    client = docker.DockerClient(base_url="unix:///var/run/docker.sock", timeout=180)
    starts: dict[str, str] = {}
    with sessions() as db:
        for deployment in db.scalars(select(Deployment).where(Deployment.status == "running")):
            set_stage(db, deployment, "Despliegue interrumpido; requiere revisión manual", "interrupted")
        for operation in db.scalars(select(DatabaseOperation).where(DatabaseOperation.status == "running")):
            operation.status = "failed"
            operation.error = "Operación interrumpida; actualiza el inventario antes de volver a intentar"
            operation.encrypted_payload = None
        db.commit()
    while True:
        with sessions() as db:
            active = list(db.scalars(
                select(Deployment).where(Deployment.status.in_(["ready", "stopped"]))
                .options(selectinload(Deployment.project))
            ))
            for deployment in active:
                try:
                    restore_secrets(db, client, deployment, cipher, starts)
                except (DockerException, ProvisionError, InvalidToken, OSError) as exc:
                    logger.error("No se pudo comprobar el despliegue %s (%s)", deployment.id, type(exc).__name__)
                    set_stage(db, deployment, "No se pudo comprobar el despliegue; requiere revisión", "stopped")
                try:
                    ensure_sso_bridge(db, client, deployment, cipher, starts)
                except (DockerException, ProvisionError, InvalidToken, OSError, tarfile.TarError) as exc:
                    logger.error("No se pudo habilitar el acceso seguro del despliegue %s (%s)", deployment.id, type(exc).__name__)
                    deployment.sso_bridge_status = "failed"
                    deployment.sso_bridge_error = "No se pudo habilitar el acceso seguro; vuelve a intentarlo"
                    db.commit()
                    if deployment.status == "running":
                        set_stage(db, deployment, "Odoo requiere revisión tras actualizar el acceso seguro", "stopped")
            operation = db.scalar(
                select(DatabaseOperation)
                .where(DatabaseOperation.status == "queued")
                .order_by(DatabaseOperation.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if operation is not None:
                process_database_operation(db, client, cipher, operation)
            deployment = db.scalar(
                select(Deployment).where(Deployment.status == "queued").order_by(Deployment.created_at)
                .options(selectinload(Deployment.project)).with_for_update(skip_locked=True).limit(1)
            )
            if deployment is None and operation is None:
                db.rollback()
                time.sleep(5)
                continue
            if deployment is None:
                db.rollback()
                continue
            set_stage(db, deployment, "Iniciando despliegue", "running")
            try:
                provision(db, client, deployment, cipher)
            except (DockerException, ProvisionError, InvalidToken, OSError, tarfile.TarError) as exc:
                logger.error("Falló el despliegue %s (%s)", deployment.id, type(exc).__name__)
                detail = str(exc) if isinstance(exc, ProvisionError) else "Error al preparar el entorno; revisa Docker y la conexión"
                set_stage(db, deployment, detail[:250] + " — pueden quedar recursos parciales", "failed")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_worker()
