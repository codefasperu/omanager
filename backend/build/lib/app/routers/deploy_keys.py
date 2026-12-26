from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deploy_keys import generate_deploy_key
from app.models import DeployKey, User
from app.routers.auth import require_roles
from app.schemas import DeployKeyCreate, DeployKeyResponse

router = APIRouter(prefix="/api/deploy-keys", tags=["deploy keys"])


@router.get("", response_model=list[DeployKeyResponse])
def list_deploy_keys(
    _user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> list[DeployKey]:
    return list(db.scalars(select(DeployKey).order_by(DeployKey.repository)))


@router.post("", response_model=DeployKeyResponse, status_code=status.HTTP_201_CREATED)
def create_deploy_key(
    payload: DeployKeyCreate,
    request: Request,
    user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
) -> DeployKey:
    if db.scalar(select(DeployKey.id).where(DeployKey.repository == payload.repository)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A key already exists for this repository")
    public_key, encrypted_private_key = generate_deploy_key(request.app.state.settings)
    deploy_key = DeployKey(
        repository=payload.repository,
        public_key=public_key,
        encrypted_private_key=encrypted_private_key,
        created_by=user.id,
    )
    db.add(deploy_key)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(DeployKey.id).where(DeployKey.repository == payload.repository)) is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A key already exists for this repository") from None
        raise
    db.refresh(deploy_key)
    return deploy_key
