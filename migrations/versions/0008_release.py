"""Organization editions, session revocation and shared request throttling."""
from alembic import op
import sqlalchemy as sa

revision = "0008_release"
down_revision = "0007_asset_versions"
branch_labels = None
depends_on = None

def upgrade():
    with op.batch_alter_table("organizations") as batch:
        batch.add_column(sa.Column("edition", sa.String(12), nullable=False, server_default="full"))
        batch.create_check_constraint("ck_org_edition", "edition IN ('lite','full')")
    op.add_column("users", sa.Column("auth_version", sa.Integer(), nullable=False, server_default="1"))
    op.create_table("request_limits",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False))
    op.create_index("ix_request_limits_window", "request_limits", ["window"])

def downgrade():
    op.drop_table("request_limits")
    op.drop_column("users", "auth_version")
    with op.batch_alter_table("organizations") as batch:
        batch.drop_constraint("ck_org_edition", type_="check")
        batch.drop_column("edition")
