"""Create deployment jobs for managed Odoo projects."""

from alembic import op
import sqlalchemy as sa

revision = "0004_create_deployments"
down_revision = "0003_create_deploy_keys"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deployments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("project_id", sa.Uuid(as_uuid=True), sa.ForeignKey("projects.id"), nullable=False, unique=True),
        sa.Column("port", sa.Integer(), nullable=False, unique=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("stage", sa.String(250), nullable=False),
        sa.Column("encrypted_config", sa.LargeBinary(), nullable=False),
        sa.Column("encrypted_db_password", sa.LargeBinary(), nullable=False),
        sa.Column("requested_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("network_id", sa.String(128)),
        sa.Column("postgres_container_id", sa.String(128)),
        sa.Column("odoo_container_id", sa.String(128)),
        sa.Column("postgres_volume", sa.String(128)),
        sa.Column("odoo_volume", sa.String(128)),
        sa.Column("addons_volume", sa.String(128)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("deployments")
