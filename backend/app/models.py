from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, LargeBinary, String, Uuid, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('super_admin', 'admin', 'operator', 'support', 'client')",
            name="ck_users_role",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    odoo_version: Mapped[str] = mapped_column(String(10), nullable=False)
    postgres_version: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    repositories: Mapped[list["ProjectRepository"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="ProjectRepository.position"
    )
    deployment: Mapped["Deployment | None"] = relationship(back_populates="project", uselist=False)


class ProjectRepository(Base):
    __tablename__ = "project_repositories"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    repository: Mapped[str] = mapped_column(String(2048), nullable=False)
    branch: Mapped[str] = mapped_column(String(100), nullable=False)
    position: Mapped[int] = mapped_column(nullable=False)
    project: Mapped[Project] = relationship(back_populates="repositories")


class DeployKey(Base):
    __tablename__ = "deploy_keys"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    repository: Mapped[str] = mapped_column(String(201), nullable=False, unique=True)
    public_key: Mapped[str] = mapped_column(String(512), nullable=False)
    encrypted_private_key: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Deployment(Base):
    __tablename__ = "deployments"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), nullable=False, unique=True)
    port: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued")
    stage: Mapped[str] = mapped_column(String(250), nullable=False, default="En espera")
    encrypted_config: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    encrypted_db_password: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    requested_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    network_id: Mapped[str | None] = mapped_column(String(128))
    postgres_container_id: Mapped[str | None] = mapped_column(String(128))
    odoo_container_id: Mapped[str | None] = mapped_column(String(128))
    postgres_volume: Mapped[str | None] = mapped_column(String(128))
    odoo_volume: Mapped[str | None] = mapped_column(String(128))
    addons_volume: Mapped[str | None] = mapped_column(String(128))
    addons_layout: Mapped[str] = mapped_column(String(16), nullable=False, default="legacy", server_default="legacy")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
    project: Mapped[Project] = relationship(back_populates="deployment")
