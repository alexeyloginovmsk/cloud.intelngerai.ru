from alembic import op
import sqlalchemy as sa
revision = "0001_auth"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    op.create_table("users", sa.Column("id",sa.Integer,primary_key=True),sa.Column("email",sa.String(254),nullable=False,unique=True),sa.Column("name",sa.String(120),nullable=False),sa.Column("password_hash",sa.String(512),nullable=False))
    op.create_table("organizations",sa.Column("id",sa.Integer,primary_key=True),sa.Column("name",sa.String(120),nullable=False))
    op.create_table("memberships",sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id"),primary_key=True),sa.Column("organization_id",sa.Integer,sa.ForeignKey("organizations.id"),primary_key=True),sa.Column("role",sa.String(16),nullable=False),sa.CheckConstraint("role IN ('owner','admin','designer','member')"))
    op.create_table("invitations",sa.Column("id",sa.Integer,primary_key=True),sa.Column("organization_id",sa.Integer,sa.ForeignKey("organizations.id"),nullable=False),sa.Column("digest",sa.String(64),nullable=False,unique=True),sa.Column("role",sa.String(16),nullable=False),sa.Column("expires_at",sa.DateTime,nullable=False),sa.Column("used",sa.Boolean,nullable=False),sa.CheckConstraint("role IN ('admin','designer','member')"))
def downgrade():
    for table in ("invitations","memberships","organizations","users"):
        op.drop_table(table)
