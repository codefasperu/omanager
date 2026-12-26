from typing import Literal
import configparser
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator, model_validator

from app.repository_urls import normalize_repository, repository_path


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    role: Literal["super_admin", "admin", "operator", "support", "client"]
    is_active: bool


class LoginResponse(BaseModel):
    user: UserResponse


class RepositoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repository: str = Field(min_length=3, max_length=2048)
    branch: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")

    @field_validator("repository")
    @classmethod
    def valid_repository(cls, value: str) -> str:
        return normalize_repository(value)

    @field_validator("branch")
    @classmethod
    def valid_branch(cls, value: str) -> str:
        if ".." in value or "//" in value or value.endswith((".", "/", ".lock")):
            raise ValueError("Invalid branch name")
        return value


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    odoo_version: str = Field(pattern=r"^[0-9]{1,2}\.0$")
    postgres_version: str = Field(pattern=r"^[0-9]{1,2}$")
    repositories: list[RepositoryInput] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def distinct_repository_paths(self) -> "ProjectCreate":
        paths = [repository_path(item.repository) for item in self.repositories]
        for index, path in enumerate(paths):
            for other in paths[:index]:
                if path == other or path in other.parents or other in path.parents:
                    raise ValueError("Dos repositorios no pueden usar la misma carpeta ni carpetas anidadas")
        return self


class RepositoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    repository: str
    branch: str


class DeploymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    port: int
    status: Literal["queued", "running", "ready", "failed", "interrupted", "stopped"]
    stage: str
    sso_bridge_status: Literal["pending", "ready", "failed"]
    sso_bridge_version: int
    sso_bridge_error: str | None
    created_at: datetime
    updated_at: datetime


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    odoo_version: str
    postgres_version: str
    created_at: datetime
    repositories: list[RepositoryResponse]
    deployment: DeploymentResponse | None


class DeploymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    port: int = Field(ge=1024, le=65535)
    master_password: SecretStr = Field(min_length=14, max_length=256)
    odoo_config: str = Field(max_length=10000)

    @field_validator("master_password")
    @classmethod
    def valid_master_password(cls, value: SecretStr) -> SecretStr:
        password = value.get_secret_value()
        if password != password.strip() or any(not c.isprintable() for c in password):
            raise ValueError("Invalid master password")
        return value

    @field_validator("odoo_config")
    @classmethod
    def valid_odoo_config(cls, value: str) -> str:
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        try:
            parser.read_string(value)
        except configparser.Error:
            raise ValueError("El archivo debe ser un INI válido con una sección [options]") from None
        if parser.sections() != ["options"] or parser.defaults():
            raise ValueError("Solo se permite la sección [options]")
        reserved = {"addons_path", "data_dir", "admin_passwd", "http_port", "http_interface", "xmlrpc_port", "xmlrpc_interface", "logfile", "server_wide_modules"}
        for key in parser["options"]:
            if key in reserved or key.startswith("db_"):
                raise ValueError(f"La opción {key} es administrada por OManager")
            if any(part in key for part in ("password", "passwd", "secret", "token", "private_key")):
                raise ValueError("No incluyas credenciales en odoo.conf")
        return value


class DatabaseCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=63, pattern=r"^[a-z][a-z0-9_]{0,62}$")
    admin_email: EmailStr
    admin_password: SecretStr = Field(min_length=14, max_length=256)

    @field_validator("name")
    @classmethod
    def valid_database_name(cls, value: str) -> str:
        if value.endswith("_") or value in {"postgres", "template0", "template1"}:
            raise ValueError("Nombre de base de datos no permitido")
        return value

    @field_validator("admin_password")
    @classmethod
    def valid_admin_password(cls, value: SecretStr) -> SecretStr:
        password = value.get_secret_value()
        if password != password.strip() or any(not character.isprintable() for character in password):
            raise ValueError("Invalid administrator password")
        return value


class OdooDatabaseUser(BaseModel):
    id: int
    name: str
    login: str


class DatabaseOperationResponse(BaseModel):
    id: UUID
    kind: Literal["list", "create", "users"]
    status: Literal["queued", "running", "completed", "failed"]
    database_name: str | None = None
    databases: list[str] | None = None
    users: list[OdooDatabaseUser] | None = None
    error: str | None = None


class DeployKeyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    repository: str = Field(min_length=3, max_length=201, pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")

    @field_validator("repository")
    @classmethod
    def canonical_repository(cls, value: str) -> str:
        return value.casefold()


class DeployKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    repository: str
    public_key: str
    created_at: datetime
