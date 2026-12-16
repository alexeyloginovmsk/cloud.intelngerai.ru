import os
import secrets
from pathlib import Path
from flask import Flask
from dotenv import load_dotenv
from extensions import db, migrate
from endpoints.health import register_health
from endpoints.auth import register_auth
from endpoints.account import register_account
from endpoints.brands import register_brands
from endpoints.projects import register_projects
from endpoints.studio import register_studio
from endpoints.assets import register_assets
import models

def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or None,
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///intelenger.sqlite3"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        AI_BASE_URL=os.getenv("AI_BASE_URL", "http://127.0.0.1:8080/v1"),
        AI_MODEL=os.getenv("AI_MODEL", "Qwen/Qwen3-4B-MLX-4bit"),
        AI_REMOTE_BASE_URL=os.getenv("AI_REMOTE_BASE_URL", ""),
        AI_REMOTE_API_KEY=os.getenv("AI_REMOTE_API_KEY", ""),
        AI_REMOTE_MODELS=os.getenv("AI_REMOTE_MODELS", ""),
        AI_TIMEOUT=float(os.getenv("AI_TIMEOUT", "120")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE","false").lower()=="true",
        MAX_CONTENT_LENGTH=6*1024*1024,
    )
    if config:
        app.config.update(config)
    if not app.config["SECRET_KEY"]:
        # Local development only; production must supply a shared secret.
        app.config["SECRET_KEY"] = secrets.token_hex(32)
    db.init_app(app)
    migrate.init_app(app, db)
    register_health(app, db)
    register_auth(app)
    register_account(app)
    register_brands(app)
    register_projects(app)
    register_studio(app)
    register_assets(app)
    return app

app = create_app()
