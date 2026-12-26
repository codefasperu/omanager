"""Add audited, passwordless access to managed Odoo databases."""

from alembic import op
import sqlalchemy as sa

revision = "0007_database_sso"
down_revision = "0006_database_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("database_operations", sa.Column("encrypted_result", sa.LargeBinary(), nullable=True))
    op.add_column("deployments", sa.Column("encrypted_sso_secret", sa.LargeBinary(), nullable=True))
    op.add_column(
        "deployments",
        sa.Column("sso_bridge_status", sa.String(length=16), server_default="pending", nullable=False),
    )
    op.add_column(
        "deployments",
        sa.Column("sso_bridge_version", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("deployments", sa.Column("sso_bridge_error", sa.String(length=250), nullable=True))
    op.drop_constraint("ck_database_operations_kind", "database_operations", type_="check")
    op.create_check_constraint(
        "ck_database_operations_kind",
        "database_operations",
        "kind IN ('list', 'create', 'users')",
    )
    op.create_check_constraint(
        "ck_deployments_sso_bridge_status",
        "deployments",
        "sso_bridge_status IN ('pending', 'ready', 'failed')",
    )
    op.create_table(
        "database_access_audit",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("deployment_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requested_by", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("ticket_id", sa.String(length=32), nullable=False),
        sa.Column("database_name", sa.String(length=63), nullable=False),
        sa.Column("odoo_user_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["deployment_id"], ["deployments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ticket_id"),
    )


def downgrade() -> None:
    op.drop_table("database_access_audit")
    op.drop_constraint("ck_deployments_sso_bridge_status", "deployments", type_="check")
    op.drop_constraint("ck_database_operations_kind", "database_operations", type_="check")
    op.create_check_constraint(
        "ck_database_operations_kind",
        "database_operations",
        "kind IN ('list', 'create')",
    )
    op.drop_column("deployments", "sso_bridge_error")
    op.drop_column("deployments", "sso_bridge_version")
    op.drop_column("deployments", "sso_bridge_status")
    op.drop_column("deployments", "encrypted_sso_secret")
    op.drop_column("database_operations", "encrypted_result")
