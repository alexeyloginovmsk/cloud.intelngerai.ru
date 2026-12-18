"""Activate the full workspace for all existing organizations."""
from alembic import op

revision = "0009_full_workspace"
down_revision = "0008_release"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("UPDATE organizations SET edition = 'full' WHERE edition = 'lite'")


def downgrade():
    # Keep access and data intact; previous organization editions cannot be inferred.
    pass
