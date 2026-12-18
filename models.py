from extensions import db
from sqlalchemy import CheckConstraint
from werkzeug.security import generate_password_hash, check_password_hash
class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(512), nullable=False)
    auth_version = db.Column(db.Integer, nullable=False, default=1, server_default="1")
    bio = db.Column(db.String(500), nullable=False, default="", server_default="")
    theme = db.Column(db.String(10), nullable=False, default="system", server_default="system")
    avatar = db.Column(db.LargeBinary, nullable=True)
    def set_password(self, value):
        self.password_hash = generate_password_hash(value, method="pbkdf2:sha256:1000000")
    def verify(self, value):
        return check_password_hash(self.password_hash, value)
class Organization(db.Model):
    __tablename__ = "organizations"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    edition = db.Column(db.String(12), nullable=False, default="full", server_default="full")
    __table_args__ = (CheckConstraint("edition IN ('lite','full')", name="ck_org_edition"),)

class Membership(db.Model):
    __tablename__ = "memberships"
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey("organizations.id"), primary_key=True)
    role = db.Column(db.String(16), nullable=False)
    __table_args__ = (CheckConstraint("role IN ('owner','admin','designer','member')"),)
class Invitation(db.Model):
    __tablename__ = "invitations"
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey("organizations.id"), nullable=False)
    digest = db.Column(db.String(64), unique=True, nullable=False)
    role = db.Column(db.String(16), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, nullable=False, default=False)
    __table_args__ = (CheckConstraint("role IN ('admin','designer','member')"),)

class Brandbook(db.Model):
    __tablename__ = "brandbooks"
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey("organizations.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(1000), nullable=False, default="")
    colors = db.Column(db.JSON, nullable=False, default=list)
    typography = db.Column(db.String(1000), nullable=False, default="")
    rules = db.Column(db.Text, nullable=False, default="")
    tone = db.Column(db.String(1000), nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="draft")
    updated_at = db.Column(db.DateTime, nullable=False, default=__import__("datetime").datetime.utcnow)
    __table_args__ = (
        db.UniqueConstraint("organization_id", "name", name="uq_brand_org_name"),
        CheckConstraint("status IN ('draft','approved','archived')", name="ck_brand_status"),
    )

class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey("organizations.id"), nullable=False, index=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brandbooks.id"), nullable=True)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="draft")
    updated_at = db.Column(db.DateTime, nullable=False, default=__import__("datetime").datetime.utcnow)
    __table_args__ = (CheckConstraint("status IN ('draft','active','review','done','archived')", name="ck_project_status"),)

class StudioChat(db.Model):
    __tablename__ = "studio_chats"
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey("organizations.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brandbooks.id"), nullable=True)
    title = db.Column(db.String(120), nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=__import__("datetime").datetime.utcnow)

class StudioMessage(db.Model):
    __tablename__ = "studio_messages"
    id = db.Column(db.Integer, primary_key=True)
    chat_id = db.Column(db.Integer, db.ForeignKey("studio_chats.id"), nullable=False, index=True)
    role = db.Column(db.String(12), nullable=False)
    content = db.Column(db.Text, nullable=False)
    __table_args__ = (CheckConstraint("role IN ('user','assistant')", name="ck_studio_role"),)


class Asset(db.Model):
    __tablename__ = "assets"
    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(db.Integer, db.ForeignKey("organizations.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    brand_id = db.Column(db.Integer, db.ForeignKey("brandbooks.id"), nullable=True)
    name = db.Column(db.String(200), nullable=False)
    mime = db.Column(db.String(100), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    data = db.deferred(db.Column(db.LargeBinary, nullable=False))
    created_at = db.Column(db.DateTime, nullable=False, default=__import__("datetime").datetime.utcnow)


class AssetVersion(db.Model):
    __tablename__ = "asset_versions"
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("assets.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    data = db.deferred(db.Column(db.LargeBinary, nullable=False))
    created_at = db.Column(db.DateTime, nullable=False, default=__import__("datetime").datetime.utcnow)


class RequestLimit(db.Model):
    __tablename__ = "request_limits"
    key = db.Column(db.String(64), primary_key=True)
    window = db.Column(db.Integer, nullable=False, index=True)
    attempts = db.Column(db.Integer, nullable=False)
