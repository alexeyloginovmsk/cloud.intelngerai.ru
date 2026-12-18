import re
import pytest
from app import create_app
from extensions import db
from models import User, Membership
@pytest.fixture
def app():
    app = create_app(dict(TESTING=True,SECRET_KEY="test-only",SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
def csrf(client):
    client.get("/register")
    with client.session_transaction() as s:
        return s["csrf"]
def register(client,email,company="",code=""):
    return client.post("/register",data=dict(csrf=csrf(client),name="Tester",email=email,password="long-test-password",company=company,code=code))
def test_owner(app):
    c=app.test_client()
    assert register(c,"owner@example.com","Company").status_code==302
    assert Membership.query.one().role=="owner"
    assert User.query.one().password_hash!="long-test-password"
    assert c.get("/").status_code==200
def test_invitation_once(app):
    owner=app.test_client()
    register(owner,"owner@example.com","Company")
    r=owner.post("/invitations",data=dict(csrf=csrf(owner),role="designer"))
    assert r.status_code==201
    code=re.search(rb"<code>([^<]+)</code>",r.data).group(1).decode()
    member=app.test_client()
    assert register(member,"member@example.com",code=code).status_code==302
    assert Membership.query.filter_by(role="designer").count()==1
    assert member.post("/invitations",data=dict(csrf=csrf(member),role="member")).status_code==403
    assert register(app.test_client(),"other@example.com",code=code).status_code==200
    assert User.query.count()==2
def test_invalid_invitation(app):
    c=app.test_client()
    assert register(c,"bad@example.com",code="invalid").status_code==200
    assert User.query.count()==0
def test_csrf(app):
    assert app.test_client().post("/register",data={}).status_code==400
def test_login_logout(app):
    c=app.test_client()
    register(c,"owner@example.com","Company")
    assert c.post("/logout",data=dict(csrf=csrf(c))).status_code==302
    assert c.get("/").status_code==302
    assert c.post("/login",data=dict(csrf=csrf(c),email="owner@example.com",password="long-test-password")).status_code==302
    assert c.get("/").status_code==200


def test_workspace_overview(app):
    from models import Project, Brandbook
    c = app.test_client()
    assert c.get("/workspace/overview").status_code == 401
    assert register(c, "overview@example.com", "Company A").status_code == 302
    oid = Membership.query.one().organization_id
    db.session.add(Project(organization_id=oid, name="Own project"))
    db.session.add(Brandbook(organization_id=oid, name="Own brand"))
    db.session.commit()
    other = app.test_client()
    assert register(other, "other@example.com", "Company B").status_code == 302
    assert other.get("/workspace/overview").json == {"projects": [], "brand_count": 0}
    response = c.get("/workspace/overview")
    assert response.status_code == 200
    assert response.json["brand_count"] == 1
    assert response.json["projects"][0]["name"] == "Own project"
    assert response.headers["Cache-Control"] == "no-store"
    assert b"overview-page" in c.get("/").data
    assert b"Own project" in c.get("/").data


def test_about_page(app):
    c = app.test_client()
    assert c.get("/about").status_code == 302
    assert register(c, "about@example.com", "Company").status_code == 302
    response = c.get("/about")
    assert response.status_code == 200
    assert b"Creative Workspace" in response.data
    assert b"Artifacts 2.0" in response.data
    assert b"js/home.js" not in response.data
