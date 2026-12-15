from app import create_app
from services.ai.gateway import LocalAI
import pytest

@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    return app.test_client()

def test_home(client):
    assert client.get("/").status_code == 302
    assert client.get("/login").status_code == 200

def test_database(client):
    assert client.get("/health").json == {"status": "ok"}

def test_ai_unavailable(client, monkeypatch):
    monkeypatch.setattr(LocalAI, "available", lambda self: False)
    assert client.get("/health/ai").status_code == 503

def test_ai_ready(client, monkeypatch):
    monkeypatch.setattr(LocalAI, "available", lambda self: True)
    assert client.get("/health/ai").status_code == 200

def test_token_limit():
    with pytest.raises(ValueError):
        LocalAI("http://127.0.0.1:8080/v1", "test").complete([], 2049)
