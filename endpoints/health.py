from flask import jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from services.ai.providers import select_gateway, public_providers

def register_health(app, db):
    @app.get("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return jsonify(status="unavailable"), 503
        return jsonify(status="ok")

    @app.get("/health/ai")
    def ai_health():
        ready = any(select_gateway(p["id"], model).available()
                    for p in public_providers() for model in p["models"][:1])
        return jsonify(status="ok" if ready else "unavailable"), 200 if ready else 503
