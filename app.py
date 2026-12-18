import os
import secrets
import logging
import click
from datetime import timedelta
from pathlib import Path
from flask import Flask, render_template, request
from dotenv import load_dotenv
from werkzeug.middleware.proxy_fix import ProxyFix
from extensions import db, migrate
from endpoints.health import register_health
from endpoints.auth import register_auth
from endpoints.account import register_account
from endpoints.brands import register_brands
from endpoints.projects import register_projects
from endpoints.studio import register_studio
from endpoints.assets import register_assets
from endpoints.team import register_team
import models

def flag(name, default="false"):
    return os.getenv(name, default).lower() in ("1", "true", "yes")

def local_secret(app):
    path = Path(app.instance_path) / "secret.key"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        # Atomic publication, including when multiple workers start together.
        tmp = path.with_name("secret." + secrets.token_hex(8))
        fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(fd, "w") as f:
                f.write(secrets.token_hex(32))
            try:
                os.link(tmp, path)
            except FileExistsError:
                pass
        finally:
            tmp.unlink(missing_ok=True)
    except OSError:
        if not path.exists():
            raise
    return path.read_text().strip()

def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    app.config.from_mapping(
        APP_ENV=os.getenv("APP_ENV","development"),
        SECRET_KEY=os.getenv("SECRET_KEY") or None,
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///intelenger.sqlite3"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        AI_MODE=os.getenv("AI_MODE", "both"),
        AI_BASE_URL=os.getenv("AI_BASE_URL", "http://127.0.0.1:8080/v1"),
        AI_MODEL=os.getenv("AI_MODEL", "Qwen/Qwen3-4B-MLX-4bit"),
        AI_REMOTE_BASE_URL=os.getenv("AI_REMOTE_BASE_URL", ""),
        AI_REMOTE_API_KEY=os.getenv("AI_REMOTE_API_KEY", ""),
        AI_REMOTE_MODELS=os.getenv("AI_REMOTE_MODELS", ""),
        AI_TIMEOUT=float(os.getenv("AI_TIMEOUT", "120")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=flag("COOKIE_SECURE") or os.getenv("APP_ENV") == "production",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        MAX_CONTENT_LENGTH=6*1024*1024,
        TRUST_PROXY=flag("TRUST_PROXY"),
    )
    if config:
        app.config.update(config)
    if app.config["APP_ENV"] == "production" and not app.testing:
        if len(app.config["SECRET_KEY"] or "") < 32:
            raise RuntimeError("Production requires a persistent SECRET_KEY of at least 32 characters.")
        app.config["SESSION_COOKIE_SECURE"] = True
        if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:"):
            raise RuntimeError("Production requires PostgreSQL. Set DATABASE_URL.")
    if not app.config["SECRET_KEY"]:
        app.config["SECRET_KEY"] = secrets.token_hex(32) if app.testing else local_secret(app)
    if app.config["AI_MODE"] not in ("local","remote","both"):
        raise RuntimeError("AI_MODE must be local, remote or both.")
    if app.config["AI_MODE"] == "remote" and not all((app.config["AI_REMOTE_BASE_URL"], app.config["AI_REMOTE_API_KEY"], app.config["AI_REMOTE_MODELS"].strip(" ,"))):
        raise RuntimeError("Remote mode requires AI_REMOTE_BASE_URL, AI_REMOTE_API_KEY, AI_REMOTE_MODELS.")
    # Enable only behind a single trusted reverse proxy; never expose that port publicly.
    if app.config["TRUST_PROXY"]:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    db.init_app(app)
    migrate.init_app(app, db)
    register_health(app, db)
    register_auth(app)
    register_account(app)
    register_brands(app)
    register_projects(app)
    register_studio(app)
    register_assets(app)
    register_team(app)
    app.logger.setLevel(logging.INFO)

    @app.cli.command("reset-password")
    @click.argument("email")
    @click.password_option(confirmation_prompt=True)
    def reset_password(email, password):
        """Operator-only recovery for an account (revokes old sessions)."""
        if not 12 <= len(password) <= 256:
            raise click.ClickException("Password must contain 12–256 characters.")
        user = models.User.query.filter_by(email=email.strip().lower()).first()
        if user is None:
            raise click.ClickException("Account not found.")
        user.set_password(password)
        user.auth_version += 1
        db.session.commit()
        app.logger.info("Operator password reset user=%s", user.id)
        click.echo("Password updated. Existing sessions revoked.")

    @app.context_processor
    def auth_visual():
        return {"auth_hero": next((f"images/{name}" for name in ("auth-hero.png", "auth-hero.jpg") if (Path(app.static_folder) / "images" / name).is_file()), None)}

    @app.after_request
    def headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if app.config["SESSION_COOKIE_SECURE"]:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if not request.path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    for status in (400,403,404,409,413,429,500,503):
        def error_page(error, status=status):
            db.session.rollback()
            return render_template("error.html", status=status), status
        app.register_error_handler(status, error_page)
    return app

app = create_app()
