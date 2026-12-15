from alembic import op
import sqlalchemy as sa
revision = "0002_account"
down_revision = "0001_auth"
branch_labels = None
depends_on = None
def upgrade():
    op.add_column("users", sa.Column("bio", sa.String(500), nullable=False, server_default=""))
    op.add_column("users", sa.Column("theme", sa.String(10), nullable=False, server_default="system"))
    op.add_column("users", sa.Column("avatar", sa.LargeBinary(), nullable=True))
def downgrade():
    with op.batch_alter_table("users") as batch:
        for name in ("avatar","theme","bio"):
            batch.drop_column(name)
