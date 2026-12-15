import os
from flask import Flask, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from dotenv import load_dotenv
from endpoints.health import register_health

db = SQLAlchemy()
migrate = Migrate()

def create_app(config=None):
    load_dotenv()
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or None,
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///intelenger.sqlite3"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        AI_BASE_URL=os.getenv("AI_BASE_URL", "http://127.0.0.1:8080/v1"),
        AI_MODEL=os.getenv("AI_MODEL", "Qwen/Qwen3-4B-MLX-4bit"),
        AI_TIMEOUT=float(os.getenv("AI_TIMEOUT", "120")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    db.init_app(app)
    migrate.init_app(app, db)
    register_health(app, db)
    @app.get("/")
    def index():
        return render_template("index.html")
    return app

app = create_app()
