from alembic import op
import sqlalchemy as sa
revision = "0004_projects"
down_revision = "0003_brands"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("projects",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("brand_id", sa.Integer, sa.ForeignKey("brandbooks.id"), nullable=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.CheckConstraint("status IN ('draft','active','review','done','archived')", name="ck_project_status"))
    op.create_index("ix_projects_organization_id", "projects", ["organization_id"])

def downgrade():
    op.drop_index("ix_projects_organization_id", table_name="projects")
    op.drop_table("projects")
