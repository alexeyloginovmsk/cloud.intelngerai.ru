import json
import pytest
from app import create_app
from extensions import db
from models import User, Organization, Membership, Brandbook, Project, StudioChat, StudioMessage
from services.ai.gateway import LocalAI

@pytest.fixture
def studio():
    app = create_app(dict(TESTING=True, SECRET_KEY="test", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    with app.app_context():
        db.create_all()
        clients=[]
        for i in range(2):
            org=Organization(name=f"Company {i}")
            user=User(name="Designer",email=f"studio{i}@example.com",password_hash="unused")
            db.session.add_all([org,user]);db.session.flush()
            db.session.add(Membership(user_id=user.id,organization_id=org.id,role="owner"))
            brand=Brandbook(organization_id=org.id,name=f"Brand {i}",status="approved",colors=["#FFFFFF"],typography="Inter",rules="Use approved colors")
            db.session.add(brand);db.session.flush()
            project=Project(organization_id=org.id,brand_id=brand.id,name=f"Project {i}",description="Design brief")
            db.session.add(project);db.session.flush()
            c=app.test_client()
            with c.session_transaction() as s:
                s.update(uid=user.id,oid=org.id,csrf="test")
            clients.append((c,project.id,brand.id))
        db.session.commit()
        yield clients
        db.session.remove()
        db.drop_all()

def test_studio_generation(studio,monkeypatch):
    client,pid,bid=studio[0]
    monkeypatch.setattr(LocalAI,"available",lambda self:True)
    def stream(self,messages,max_tokens):
        assert "Use approved colors" in messages[0]["content"]
        assert "Design brief" in messages[0]["content"]
        yield "Hello"
        yield " world"
    monkeypatch.setattr(LocalAI,"stream",stream)
    assert client.get("/studio").status_code==200
    response=client.post("/studio/generate",data=dict(csrf="test",prompt="Create a concept",project_id=str(pid)),buffered=True)
    assert response.status_code==200
    events=[json.loads(line) for line in response.data.splitlines()]
    cid=events[0]["chat_id"]
    assert events[-1]["done"]
    assert StudioMessage.query.filter_by(chat_id=cid,role="assistant").one().content=="Hello world"
    assert client.get(f"/studio/{cid}").status_code==200
    assert studio[1][0].get(f"/studio/{cid}").status_code==404

def test_studio_context_validation(studio,monkeypatch):
    client,pid,bid=studio[0]
    monkeypatch.setattr(LocalAI,"available",lambda self:True)
    assert client.post("/studio/generate",data=dict(csrf="test",prompt="test",project_id=str(studio[1][1]))).status_code==400
    assert client.post("/studio/generate",data=dict(csrf="test",prompt="test",brand_id=str(studio[1][2]))).status_code==400
    assert client.post("/studio/generate",data=dict(prompt="test")).status_code==400
    assert StudioChat.query.count()==0

def test_studio_offline(studio,monkeypatch):
    client,_,_=studio[0]
    monkeypatch.setattr(LocalAI,"available",lambda self:False)
    assert client.post("/studio/generate",data=dict(csrf="test",prompt="test")).status_code==503
    assert StudioChat.query.count()==0


def test_provider_allowlist(studio):
    client, _, _ = studio[0]
    for fields in ({"provider": "unknown"}, {"provider": "local", "model": "unlisted"}):
        assert client.post("/studio/generate", data=dict(csrf="test", prompt="test", **fields)).status_code == 400
        assert client.get("/studio/status", query_string=fields).status_code == 400
    assert StudioChat.query.count() == 0

def test_remote_provider(studio, monkeypatch):
    from flask import current_app
    from services.ai.providers import select_gateway, public_providers
    current_app.config.update(AI_MODE="both", AI_REMOTE_BASE_URL="https://example.com/v1",
                              AI_REMOTE_API_KEY="test-secret", AI_REMOTE_MODELS="model-a, model-b")
    gateway = select_gateway("remote", "model-b")
    assert gateway.model == "model-b"
    assert gateway.headers["Authorization"] == "Bearer test-secret"
    assert "test-secret" not in json.dumps(public_providers())
    monkeypatch.setattr(LocalAI, "available", lambda self: True)
    def stream(self, messages, max_tokens):
        assert self.model == "model-b"
        yield "Answer"
    monkeypatch.setattr(LocalAI, "stream", stream)
    client, _, _ = studio[0]
    response = client.post("/studio/generate", data=dict(csrf="test", prompt="test",
                           provider="remote", model="model-b"), buffered=True)
    assert response.status_code == 200
    assert json.loads(response.data.splitlines()[-1])["done"]
    assert b"test-secret" not in client.get("/studio").data


def test_chat_management(studio, monkeypatch):
    client, _, _ = studio[0]
    other = studio[1][0]
    monkeypatch.setattr(LocalAI, "available", lambda self: True)
    monkeypatch.setattr(LocalAI, "stream", lambda self, messages, max_tokens: iter(["Answer"]))
    result = client.post("/studio/generate", data=dict(csrf="test", prompt="Hello"), buffered=True)
    cid = json.loads(result.data.splitlines()[0])["chat_id"]
    assert other.post(f"/studio/{cid}/rename", data=dict(csrf="test", title="Other")).status_code == 404
    assert other.post(f"/studio/{cid}/delete", data=dict(csrf="test")).status_code == 404
    assert client.post(f"/studio/{cid}/rename", data=dict(title="No CSRF")).status_code == 400
    assert client.post(f"/studio/{cid}/rename", data=dict(csrf="test", title=" ")).status_code == 400
    assert client.post(f"/studio/{cid}/rename", data=dict(csrf="test", title="Renamed")).json["title"] == "Renamed"
    assert client.post(f"/studio/{cid}/delete", data=dict(csrf="test")).json["deleted"]
    assert StudioChat.query.count() == 0
    assert StudioMessage.query.count() == 0
