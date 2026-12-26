import json
import base64
import hashlib
import hmac
import re
import secrets
import time
from html import escape
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs
from uuid import UUID

from cryptography.fernet import Fernet
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import DatabaseAccessAudit, DatabaseOperation, Deployment, Project, User
from app.routers.auth import require_roles
from app.schemas import DatabaseCreateRequest, DatabaseOperationResponse, OdooDatabaseUser

router = APIRouter(prefix="/api/projects", tags=["project databases"])
DATABASE_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")
SSO_BRIDGE_VERSION = 2
SSO_TICKET_TTL = 60


def ready_deployment(project_id: UUID, db: Session) -> Deployment:
    project = db.scalar(
        select(Project).where(Project.id == project_id).options(selectinload(Project.deployment))
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyecto no encontrado")
    deployment = project.deployment
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El proyecto aún no tiene una instancia")
    if deployment.status != "ready" or not deployment.postgres_container_id or not deployment.odoo_container_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La instancia no está disponible")
    return deployment


def operation_response(operation: DatabaseOperation, cipher: Fernet | None = None) -> DatabaseOperationResponse:
    users = None
    if operation.kind == "users" and operation.encrypted_result and cipher:
        try:
            users = json.loads(cipher.decrypt(operation.encrypted_result))
        except (InvalidToken, ValueError):
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="No se pudo recuperar la lista de usuarios") from None
    return DatabaseOperationResponse(
        id=operation.id,
        kind=operation.kind,
        status=operation.status,
        database_name=operation.database_name,
        databases=operation.result if operation.kind in {"list", "create"} else None,
        users=users,
        error=operation.error,
    )


@router.get("/{project_id}/databases", response_model=DatabaseOperationResponse)
def list_project_databases(
    project_id: UUID,
    refresh: bool = False,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> DatabaseOperationResponse:
    deployment = ready_deployment(project_id, db)
    recent_operation = db.scalar(
        select(DatabaseOperation)
        .where(DatabaseOperation.deployment_id == deployment.id, DatabaseOperation.kind == "list")
        .order_by(DatabaseOperation.created_at.desc())
        .limit(1)
    )
    if recent_operation is not None:
        if recent_operation.status in {"queued", "running"}:
            return operation_response(recent_operation)
        created_at = recent_operation.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if not refresh and recent_operation.status == "completed" and datetime.now(timezone.utc) - created_at < timedelta(seconds=10):
            return operation_response(recent_operation)

    operation = DatabaseOperation(deployment_id=deployment.id, requested_by=_user.id, kind="list")
    db.add(operation)
    db.commit()
    db.refresh(operation)
    return operation_response(operation)


@router.post("/{project_id}/databases", response_model=DatabaseOperationResponse, status_code=status.HTTP_202_ACCEPTED)
def create_project_database(
    project_id: UUID,
    payload: DatabaseCreateRequest,
    request: Request,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> DatabaseOperationResponse:
    deployment = ready_deployment(project_id, db)
    db.scalar(select(Deployment.id).where(Deployment.id == deployment.id).with_for_update())
    db.refresh(deployment)
    if deployment.status != "ready":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La instancia no está disponible")
    pending = db.scalar(
        select(DatabaseOperation.id).where(
            DatabaseOperation.deployment_id == deployment.id,
            DatabaseOperation.kind == "create",
            DatabaseOperation.status.in_(("queued", "running")),
        )
    )
    if pending is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya hay una creación de base en curso")

    cipher = Fernet(request.app.state.settings.secrets_encryption_key.get_secret_value().encode("ascii"))
    encrypted_payload = cipher.encrypt(json.dumps({
        "name": payload.name,
        "admin_email": str(payload.admin_email),
        "admin_password": payload.admin_password.get_secret_value(),
    }).encode("utf-8"))
    operation = DatabaseOperation(
        deployment_id=deployment.id,
        requested_by=_user.id,
        kind="create",
        database_name=payload.name,
        encrypted_payload=encrypted_payload,
    )
    db.add(operation)
    db.commit()
    db.refresh(operation)
    return operation_response(operation)


@router.get("/{project_id}/databases/{database_name}/users", response_model=DatabaseOperationResponse)
def list_database_users(
    project_id: UUID,
    database_name: str,
    request: Request,
    refresh: bool = False,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> DatabaseOperationResponse:
    if not DATABASE_NAME_PATTERN.fullmatch(database_name):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Nombre de base no válido")
    deployment = ready_deployment(project_id, db)
    cipher = Fernet(request.app.state.settings.secrets_encryption_key.get_secret_value().encode("ascii"))
    recent_operation = db.scalar(
        select(DatabaseOperation)
        .where(
            DatabaseOperation.deployment_id == deployment.id,
            DatabaseOperation.kind == "users",
            DatabaseOperation.database_name == database_name,
        )
        .order_by(DatabaseOperation.created_at.desc())
        .limit(1)
    )
    if recent_operation is not None:
        if recent_operation.status in {"queued", "running"}:
            return operation_response(recent_operation, cipher)
        created_at = recent_operation.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if not refresh and recent_operation.status == "completed" and datetime.now(timezone.utc) - created_at < timedelta(seconds=10):
            return operation_response(recent_operation, cipher)

    operation = DatabaseOperation(
        deployment_id=deployment.id,
        requested_by=_user.id,
        kind="users",
        database_name=database_name,
    )
    db.add(operation)
    db.commit()
    db.refresh(operation)
    return operation_response(operation, cipher)


@router.post("/{project_id}/databases/{database_name}/connect", response_class=HTMLResponse)
async def connect_to_database(
    project_id: UUID,
    database_name: str,
    request: Request,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> Response:
    if not DATABASE_NAME_PATTERN.fullmatch(database_name) or database_name in {"postgres", "template0", "template1"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Nombre de base no válido")
    deployment = ready_deployment(project_id, db)
    if deployment.sso_bridge_status != "ready" or deployment.sso_bridge_version != SSO_BRIDGE_VERSION or not deployment.encrypted_sso_secret:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El acceso seguro a Odoo aún no está disponible")
    recent_inventories = db.scalars(
        select(DatabaseOperation)
        .where(
            DatabaseOperation.deployment_id == deployment.id,
            DatabaseOperation.kind.in_(("list", "create")),
            DatabaseOperation.status == "completed",
        )
        .order_by(DatabaseOperation.created_at.desc())
        .limit(10)
    )
    if not any(database_name in (operation.result or []) for operation in recent_inventories):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Actualiza el inventario de bases antes de conectar")
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/x-www-form-urlencoded":
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Formato de solicitud no admitido")
    body = await request.body()
    if len(body) > 128:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Solicitud demasiado grande")
    try:
        values = parse_qs(body.decode("ascii"), strict_parsing=True, max_num_fields=1)
        user_value = values.get("user_id", ["2"])[0]
        if set(values) != {"user_id"} or not user_value.isdecimal() or len(user_value) > 10:
            raise ValueError
        odoo_user_id = int(user_value)
        if odoo_user_id <= 1:
            raise ValueError
    except (UnicodeDecodeError, ValueError):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Usuario Odoo no válido") from None

    encryption_key = request.app.state.settings.secrets_encryption_key.get_secret_value().encode("ascii")
    try:
        signing_key = Fernet(encryption_key).decrypt(deployment.encrypted_sso_secret)
    except InvalidToken:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No se pudo validar el acceso seguro a Odoo") from None
    now = int(time.time())
    ticket_id = secrets.token_hex(16)
    payload = {
        "aud": "omanager-odoo-sso-v1",
        "db": database_name,
        "exp": now + SSO_TICKET_TTL,
        "iat": now,
        "jti": ticket_id,
        "operator": str(_user.id),
        "uid": odoo_user_id,
    }
    encoded_payload = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).rstrip(b"=").decode("ascii")
    signature = hmac.new(signing_key, encoded_payload.encode("ascii"), hashlib.sha256).digest()
    encoded_signature = base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii")
    ticket = f"{encoded_payload}.{encoded_signature}"
    db.add(DatabaseAccessAudit(
        deployment_id=deployment.id,
        requested_by=_user.id,
        ticket_id=ticket_id,
        database_name=database_name,
        odoo_user_id=odoo_user_id,
    ))
    db.commit()

    action = f"http://localhost:{deployment.port}/omanager/sso"
    page = (
        '<!doctype html><html lang="es"><meta charset="utf-8">'
        '<form id="omanager-sso" method="post" action="'
        + escape(action, quote=True)
        + '"><input type="hidden" name="ticket" value="'
        + escape(ticket, quote=True)
        + '"><noscript><button type="submit">Continuar a Odoo</button></noscript></form>'
        '<script>document.getElementById("omanager-sso").submit()</script></html>'
    )
    return HTMLResponse(
        page,
        headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": f"default-src 'none'; form-action {action}; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
            "Referrer-Policy": "no-referrer",
        },
    )


@router.post("/{project_id}/sso-bridge/retry", status_code=status.HTTP_202_ACCEPTED)
def retry_sso_bridge(
    project_id: UUID,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    project = db.scalar(
        select(Project).where(Project.id == project_id).options(selectinload(Project.deployment))
    )
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyecto no encontrado")
    deployment = project.deployment
    if deployment is None or deployment.status not in {"ready", "stopped"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="La instancia no está disponible para reintentar")
    if deployment.sso_bridge_status != "failed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El acceso seguro no requiere reintento")
    deployment.sso_bridge_status = "pending"
    deployment.sso_bridge_error = None
    deployment.sso_bridge_version = 0
    db.commit()
    return {"status": "pending"}


@router.get("/{project_id}/database-operations/{operation_id}", response_model=DatabaseOperationResponse)
def get_database_operation(
    project_id: UUID,
    operation_id: UUID,
    request: Request,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> DatabaseOperationResponse:
    operation = db.scalar(
        select(DatabaseOperation)
        .join(Deployment, DatabaseOperation.deployment_id == Deployment.id)
        .where(DatabaseOperation.id == operation_id, Deployment.project_id == project_id)
    )
    if operation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Operación no encontrada")
    cipher = Fernet(request.app.state.settings.secrets_encryption_key.get_secret_value().encode("ascii"))
    return operation_response(operation, cipher)
