from alembic import op
import sqlalchemy as sa
revision = "0007_asset_versions"
down_revision = "0006_assets"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("asset_versions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("asset_id", sa.Integer, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False))
    op.create_index("ix_asset_versions_asset_id", "asset_versions", ["asset_id"])

def downgrade():
    op.drop_table("asset_versions")
