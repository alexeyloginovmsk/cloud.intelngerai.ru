from alembic import op
import sqlalchemy as sa
revision = "0005_studio"
down_revision = "0004_projects"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("studio_chats",
        sa.Column("id",sa.Integer,primary_key=True),
        sa.Column("organization_id",sa.Integer,sa.ForeignKey("organizations.id"),nullable=False),
        sa.Column("user_id",sa.Integer,sa.ForeignKey("users.id"),nullable=False),
        sa.Column("project_id",sa.Integer,sa.ForeignKey("projects.id"),nullable=True),
        sa.Column("brand_id",sa.Integer,sa.ForeignKey("brandbooks.id"),nullable=True),
        sa.Column("title",sa.String(120),nullable=False),
        sa.Column("updated_at",sa.DateTime,nullable=False))
    op.create_index("ix_studio_chats_user_id","studio_chats",["user_id"])
    op.create_table("studio_messages",
        sa.Column("id",sa.Integer,primary_key=True),
        sa.Column("chat_id",sa.Integer,sa.ForeignKey("studio_chats.id"),nullable=False),
        sa.Column("role",sa.String(12),nullable=False),
        sa.Column("content",sa.Text,nullable=False),
        sa.CheckConstraint("role IN ('user','assistant')",name="ck_studio_role"))
    op.create_index("ix_studio_messages_chat_id","studio_messages",["chat_id"])

def downgrade():
    op.drop_table("studio_messages")
    op.drop_table("studio_chats")
