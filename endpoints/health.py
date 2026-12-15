from flask import jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from services.ai.gateway import LocalAI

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
        gateway = LocalAI(app.config["AI_BASE_URL"], app.config["AI_MODEL"], app.config["AI_TIMEOUT"])
        ready = gateway.available()
        return jsonify(status="ok" if ready else "unavailable"), 200 if ready else 503
