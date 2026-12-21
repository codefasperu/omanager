"""Support repository URLs and preserve existing addon layouts."""

from alembic import op
import sqlalchemy as sa

revision = "0005_repository_urls_and_layout"
down_revision = "0004_create_deployments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("project_repositories", "repository", existing_type=sa.String(201), type_=sa.String(2048), existing_nullable=False)
    op.add_column("deployments", sa.Column("addons_layout", sa.String(16), nullable=False, server_default="legacy"))


def downgrade() -> None:
    op.drop_column("deployments", "addons_layout")
    op.alter_column("project_repositories", "repository", existing_type=sa.String(2048), type_=sa.String(201), existing_nullable=False)
