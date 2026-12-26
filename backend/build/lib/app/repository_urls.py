import re
import ipaddress
from pathlib import PurePosixPath
from urllib.parse import urlsplit, urlunsplit

LEGACY_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
PATH_COMPONENT = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}\Z")
HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")


def normalize_repository(value: str) -> str:
    if LEGACY_REPOSITORY.fullmatch(value):
        value = f"https://github.com/{value}"
    if len(value) > 2048 or any(character in value for character in "?#%\\"):
        raise ValueError("Usa una URL HTTPS pública sin credenciales ni parámetros")
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError("URL de repositorio inválida") from None
    if (
        parsed.scheme != "https" or not hostname or parsed.username is not None
        or parsed.password is not None or not parsed.path.startswith("/")
        or parsed.netloc.endswith(":") or port == 0
    ):
        raise ValueError("Usa una URL HTTPS pública sin credenciales")
    hostname = hostname.lower()
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        raise ValueError("El servidor del repositorio debe ser un dominio público")
    labels = hostname.split(".")
    if len(hostname) > 253 or len(labels) < 2 or not all(HOST_LABEL.fullmatch(label) for label in labels):
        raise ValueError("El servidor del repositorio debe ser un dominio público")
    components = parsed.path[1:].split("/")
    if len(components) < 2 or not all(PATH_COMPONENT.fullmatch(part) and part not in {".", ".."} for part in components):
        raise ValueError("La URL debe incluir propietario y repositorio")
    if components[-1].lower().endswith(".git") and len(components[-1]) == 4:
        raise ValueError("El nombre del repositorio no es válido")
    authority = hostname if port is None else f"{hostname}:{port}"
    return urlunsplit(("https", authority, "/" + "/".join(components), "", ""))


def repository_path(value: str) -> PurePosixPath:
    components = urlsplit(normalize_repository(value)).path[1:].split("/")
    if components[-1].lower().endswith(".git"):
        components[-1] = components[-1][:-4]
    return PurePosixPath(*(part.lower() for part in components))
