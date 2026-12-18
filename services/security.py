"""Security helpers shared by every application worker."""
import hashlib
import time
from flask import abort, current_app, request, session
from sqlalchemy import delete
from extensions import db
from models import Membership, Organization, RequestLimit, User

def current_membership():
    uid, oid = session.get("uid"), session.get("oid")
    if not uid or not oid:
        return None
    user = db.session.get(User, uid)
    if not user:
        session.clear()
        return None
    # Tests may construct a session directly; production requires the version.
    if session.get("auth_version", user.auth_version if current_app.testing else None) != user.auth_version:
        session.clear()
        return None
    return db.session.get(Membership, (uid, oid))

def start_session(user, oid):
    session.clear()
    session.permanent = True
    session.update(uid=user.id, oid=oid, auth_version=user.auth_version)

def require_full(m):
    if db.session.get(Organization, m.organization_id).edition != "full":
        abort(403, description="Эта функция доступна в полной версии IntelengerAI.")

def consume_limit(scope, identity, maximum, seconds=60):
    """Atomic fixed-window quota using SQLite or PostgreSQL UPSERT."""
    if current_app.testing and not current_app.config.get("ENFORCE_TEST_LIMITS"):
        return True
    now = int(time.time())
    bucket = now // seconds * seconds
    key = hashlib.sha256(f"{scope}:{identity}:{bucket}".encode()).hexdigest()
    dialect = db.session.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    else:
        raise RuntimeError("Unsupported database for rate limiting")
    stmt = insert(RequestLimit).values(key=key, window=bucket, attempts=1)
    stmt = stmt.on_conflict_do_update(index_elements=["key"],
        set_={"attempts": RequestLimit.attempts + 1},
        where=RequestLimit.attempts < maximum).returning(RequestLimit.attempts)
    allowed = db.session.execute(stmt).scalar_one_or_none()
    # Keep counters bounded without making every request scan the table.
    if now % 60 == 0:
        db.session.execute(delete(RequestLimit).where(RequestLimit.window < now - 86400))
    db.session.commit()
    return allowed is not None

def client_identity():
    return request.remote_addr or "unknown"
