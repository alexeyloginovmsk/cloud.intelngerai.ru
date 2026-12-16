from alembic import op
import sqlalchemy as sa
revision = "0006_assets"
down_revision = "0005_studio"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("assets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id"), nullable=True),
        sa.Column("brand_id", sa.Integer, sa.ForeignKey("brandbooks.id"), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("mime", sa.String(100), nullable=False),
        sa.Column("size", sa.Integer, nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False))
    op.create_index("ix_assets_organization_id", "assets", ["organization_id"])

def downgrade():
    op.drop_table("assets")
