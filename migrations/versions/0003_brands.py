from alembic import op
import sqlalchemy as sa
revision = "0003_brands"
down_revision = "0002_account"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("brandbooks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("organization_id", sa.Integer, sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(1000), nullable=False),
        sa.Column("colors", sa.JSON, nullable=False),
        sa.Column("typography", sa.String(1000), nullable=False),
        sa.Column("rules", sa.Text, nullable=False),
        sa.Column("tone", sa.String(1000), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("organization_id", "name", name="uq_brand_org_name"),
        sa.CheckConstraint("status IN ('draft','approved','archived')", name="ck_brand_status"))
    op.create_index("ix_brandbooks_organization_id", "brandbooks", ["organization_id"])

def downgrade():
    op.drop_index("ix_brandbooks_organization_id", table_name="brandbooks")
    op.drop_table("brandbooks")
