"""Add management_enabled column to API key

Revision ID: fe088b7439d0
Revises: 7e52753f0ec6
Create Date: 2026-12-11 12:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "fe088b7439d0"
down_revision = "7e52753f0ec6"
branch_labels = None
depends_on = None


def upgrade():
    """
    By default, all existing API keys are data-plane only.
    Management-enabled API keys are opt-in at issuance time.
    """
    op.add_column(
        "api_key", sa.Column("management_enabled", sa.Boolean(), nullable=True)
    )
    op.execute("UPDATE \"api_key\" SET management_enabled = false WHERE management_enabled IS NULL")
    op.alter_column("api_key", "management_enabled", nullable=False)


def downgrade():
    op.drop_column("api_key", "management_enabled")
