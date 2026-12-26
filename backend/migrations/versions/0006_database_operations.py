"""Queue database inventory and creation for managed deployments."""

from alembic import op
import sqlalchemy as sa

revision = "0006_database_operations"
down_revision = "0005_repository_urls_and_layout"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "database_operations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("deployment_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("database_name", sa.String(length=63), nullable=True),
        sa.Column("encrypted_payload", sa.LargeBinary(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error", sa.String(length=250), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("kind IN ('list', 'create')", name="ck_database_operations_kind"),
        sa.CheckConstraint("status IN ('queued', 'running', 'completed', 'failed')", name="ck_database_operations_status"),
        sa.ForeignKeyConstraint(["deployment_id"], ["deployments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_database_operations_deployment_status", "database_operations", ["deployment_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_database_operations_deployment_status", table_name="database_operations")
    op.drop_table("database_operations")
