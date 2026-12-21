"""Store encrypted SSH deploy keys for GitHub repositories."""

from alembic import op
import sqlalchemy as sa

revision = "0003_create_deploy_keys"
down_revision = "0002_create_projects"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deploy_keys",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("repository", sa.String(201), nullable=False, unique=True),
        sa.Column("public_key", sa.String(512), nullable=False),
        sa.Column("encrypted_private_key", sa.LargeBinary(), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("deploy_keys")
