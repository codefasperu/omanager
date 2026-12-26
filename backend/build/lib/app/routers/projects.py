import secrets
from uuid import UUID

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Deployment, Project, ProjectRepository, User
from app.routers.auth import require_roles
from app.schemas import DeploymentCreate, ProjectCreate, ProjectResponse

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> list[Project]:
    return list(db.scalars(select(Project).options(selectinload(Project.repositories), selectinload(Project.deployment)).order_by(Project.created_at.desc())))


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> Project:
    project = Project(
        name=payload.name,
        odoo_version=payload.odoo_version,
        postgres_version=payload.postgres_version,
        repositories=[
            ProjectRepository(repository=item.repository, branch=item.branch, position=index)
            for index, item in enumerate(payload.repositories)
        ],
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.put("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: UUID,
    payload: ProjectCreate,
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if project.deployment is not None:
        raise HTTPException(status_code=409, detail="No se puede editar un proyecto con despliegue")
    project.name = payload.name
    project.odoo_version = payload.odoo_version
    project.postgres_version = payload.postgres_version
    project.repositories = [
        ProjectRepository(repository=item.repository, branch=item.branch, position=index)
        for index, item in enumerate(payload.repositories)
    ]
    db.commit()
    db.refresh(project)
    return project


@router.post("/{project_id}/deploy", response_model=ProjectResponse, status_code=status.HTTP_202_ACCEPTED)
def deploy_project(
    project_id: UUID,
    payload: DeploymentCreate,
    request: Request,
    user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if project.deployment is not None:
        raise HTTPException(status_code=409, detail="El proyecto ya tiene un despliegue")
    if project.odoo_version != "19.0" or project.postgres_version != "16":
        raise HTTPException(status_code=422, detail="Por ahora solo se admite Odoo 19.0 con PostgreSQL 16")
    if db.scalar(select(Deployment.id).where(Deployment.port == payload.port)) is not None:
        raise HTTPException(status_code=409, detail="El puerto ya está asignado a otro proyecto")

    cipher = Fernet(request.app.state.settings.secrets_encryption_key.get_secret_value().encode("ascii"))
    config = payload.odoo_config.rstrip() + "\nadmin_passwd = " + payload.master_password.get_secret_value() + "\n"
    project.deployment = Deployment(
        port=payload.port,
        status="queued",
        stage="En espera del aprovisionador",
        encrypted_config=cipher.encrypt(config.encode("utf-8")),
        encrypted_db_password=cipher.encrypt(secrets.token_urlsafe(32).encode("ascii")),
        encrypted_sso_secret=cipher.encrypt(secrets.token_bytes(32)),
        addons_layout="public-v1",
        requested_by=user.id,
    )
    db.add(project)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(Deployment.id).where(Deployment.port == payload.port)) is not None:
            raise HTTPException(status_code=409, detail="El puerto ya está asignado a otro proyecto") from None
        raise
    db.refresh(project)
    return project
