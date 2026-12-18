import re
from io import BytesIO
from pathlib import Path
import pytest
from app import create_app
from extensions import db
from models import Organization, Membership, Invitation, Project, User, Asset
from services.ai.gateway import LocalAI
from services.security import consume_limit

@pytest.fixture
def instance():
    app = create_app(dict(TESTING=True, SECRET_KEY="test", APP_ENV="development",
                          AI_MODE="both", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()

def token(c):
    c.get("/register")
    with c.session_transaction() as s:
        return s["csrf"]

def signup(c, email, company="", code="", edition="full"):
    return c.post("/register", data=dict(csrf=token(c), name="Tester", email=email,
        company=company, code=code, edition=edition, password="long-test-password"))

def test_full_workspace_ignores_client_edition_and_invitations(instance):
    owner, teammate, legacy = [instance.test_client() for _ in range(3)]
    assert b'name="edition"' not in owner.get("/register").data
    assert signup(owner,"owner@example.com","Owner org",edition="lite").status_code==302
    assert signup(legacy,"legacy@example.com","Legacy org",edition="other").status_code==302
    assert {org.edition for org in Organization.query.all()}=={"full"}
    assert b'data-edition="full"' in owner.get("/").data
    assert b'name="edition"' not in owner.get("/").data
    assert b'name="edition"' not in owner.get("/team").data
    assert b'Artifacts 2.0' in owner.get("/about").data
    assert b'studio-attachments' in owner.get("/studio").data
    assert owner.post("/team/edition",data=dict(csrf=token(owner),edition="lite")).status_code==403
    inv = owner.post("/invitations",data=dict(csrf=token(owner),role="member"))
    code = re.search(rb"<code>([^<]+)</code>",inv.data).group(1).decode()
    assert signup(teammate,"member@example.com",code=code,edition="lite").status_code==302
    assert b'data-edition="full"' in teammate.get("/").data
    assert Organization.query.count()==2

def test_reserved_lite_policy_remains_server_enforced(instance):
    c=instance.test_client()
    signup(c,"lite2@example.com","Lite 2",edition="lite")
    org=Organization.query.one()
    org.edition="lite"  # simulate future server-side policy, not a user action
    project=Project(name="A",organization_id=org.id)
    db.session.add(project)
    db.session.commit()
    assert c.post("/assets/upload", data={"csrf":token(c),"file":(BytesIO(b"brief"),"brief.txt")}).status_code==303
    payload=dict(csrf=token(c), title="A", language="svg", project_id=str(project.id), code="<svg></svg>")
    assert c.post("/assets/artifact",data=payload).status_code==403
    assert c.post("/studio/generate",data=dict(csrf=token(c),prompt="test",asset_id=str(Asset.query.one().id))).status_code==403
    assert c.post("/team/edition",data=dict(csrf=token(c),edition="full")).status_code==403
    org.edition="full"
    db.session.commit()
    response=c.post("/assets/artifact",data=payload)
    assert response.status_code==200
    aid=response.json["id"]
    assert c.get(f"/assets/{aid}/versions").status_code==200
    org.edition="lite"
    db.session.commit()
    assert c.get(f"/assets/{aid}/versions").status_code==403
    assert c.get(f"/assets/{aid}/download").status_code==200

def test_team_permissions_and_revoked_access(instance):
    owner, member, outsider=[instance.test_client() for _ in range(3)]
    signup(owner,"owner@example.com","Owner")
    signup(outsider,"outsider@example.com","Outsider")
    res=owner.post("/invitations",data=dict(csrf=token(owner),role="designer"))
    code=re.search(rb"<code>([^<]+)</code>",res.data).group(1).decode()
    signup(member,"designer@example.com",code=code)
    uid=User.query.filter_by(email="designer@example.com").one().id
    assert owner.get("/team").status_code==200
    assert outsider.post(f"/team/members/{uid}/remove",data=dict(csrf=token(outsider))).status_code==404
    assert member.post("/team/edition",data=dict(csrf=token(member),edition="lite")).status_code==403
    assert owner.post(f"/team/members/{uid}/role",data=dict(csrf=token(owner),role="member")).status_code==303
    assert owner.post(f"/team/members/{uid}/remove",data=dict(csrf=token(owner))).status_code==303
    assert member.get("/").status_code==302

def test_session_revocation(instance):
    first, second=instance.test_client(),instance.test_client()
    signup(first,"session@example.com","Session")
    assert second.post("/login",data=dict(csrf=token(second),email="session@example.com",password="long-test-password")).status_code==302
    assert first.post("/account/password",data=dict(csrf=token(first),old="long-test-password",new="new-long-password")).status_code==302
    assert second.get("/").status_code==302

def test_remote_only(instance,monkeypatch):
    instance.config.update(AI_MODE="remote", AI_REMOTE_BASE_URL="https://example.com/v1",
        AI_REMOTE_API_KEY="test-only", AI_REMOTE_MODELS="example-model")
    from services.ai.providers import public_providers, select_gateway
    assert public_providers()==[{"id":"remote","label":"Внешний провайдер","models":["example-model"]}]
    assert select_gateway().model=="example-model"
    with pytest.raises(ValueError):
        select_gateway("local")
    c=instance.test_client()
    signup(c,"remote@example.com","Remote")
    monkeypatch.setattr(LocalAI,"available",lambda self:True)
    monkeypatch.setattr(LocalAI,"stream",lambda self,*args,**kwargs:iter(["Ответ"]))
    assert c.get("/health/ai").status_code==200
    assert b"test-only" not in c.get("/studio").data
    assert c.post("/studio/generate",data=dict(csrf=token(c),prompt="test"),buffered=True).status_code==200

def test_shared_rate_limit(instance):
    instance.config["ENFORCE_TEST_LIMITS"]=True
    assert consume_limit("unit","example",2,600)
    assert consume_limit("unit","example",2,600)
    assert not consume_limit("unit","example",2,600)

def test_migration_preserves_existing_organizations(tmp_path):
    from flask_migrate import upgrade
    from sqlalchemy import text
    app=create_app(dict(TESTING=True, SECRET_KEY="test", APP_ENV="development", AI_MODE="local",
        SQLALCHEMY_DATABASE_URI="sqlite:///"+str(tmp_path/"migration.db")))
    directory=str(Path(__file__).resolve().parents[1]/"migrations")
    with app.app_context():
        upgrade(directory=directory,revision="0007_asset_versions")
        db.session.execute(text("INSERT INTO organizations (name) VALUES ('Existing')"))
        db.session.commit()
        upgrade(directory=directory,revision="0008_release")
        existing=Organization.query.one()
        existing.edition="lite"
        project=Project(name="Keep this project",organization_id=existing.id)
        db.session.add(project)
        db.session.commit()
        upgrade(directory=directory)
        db.session.expire_all()
        assert Organization.query.one().edition=="full"
        assert Project.query.one().name=="Keep this project"

def test_production_validation():
    with pytest.raises(RuntimeError,match="SECRET_KEY"):
        create_app(dict(TESTING=False,APP_ENV="production",SECRET_KEY="short"))
    with pytest.raises(RuntimeError,match="PostgreSQL"):
        create_app(dict(TESTING=False,APP_ENV="production",SECRET_KEY="x"*40,
            SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))


def test_operator_password_reset(instance):
    c=instance.test_client()
    signup(c,"reset@example.com","Reset")
    result=instance.test_cli_runner().invoke(args=["reset-password","reset@example.com"],
        input="new-long-password\nnew-long-password\n")
    assert result.exit_code==0, result.output
    assert c.get("/").status_code==302
    assert c.post("/login",data=dict(csrf=token(c),email="reset@example.com",
        password="new-long-password")).status_code==302
