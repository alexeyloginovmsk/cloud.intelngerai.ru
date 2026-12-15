import pytest
from app import create_app
from extensions import db
from models import User, Organization, Membership, Brandbook
from services.brand_context import approved_brand_context

@pytest.fixture
def clients():
    app = create_app(dict(TESTING=True, SECRET_KEY="test", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    with app.app_context():
        db.create_all()
        result = []
        first_org = None
        for i, role in enumerate(("owner", "member", "owner")):
            u = User(name="Tester", email=f"brand{i}@example.com", password_hash="unused")
            db.session.add(u)
            if i != 1:
                o = Organization(name=f"Company {i}")
                db.session.add(o)
                db.session.flush()
                if i == 0:
                    first_org = o.id
                oid = o.id
            else:
                oid = first_org
                db.session.flush()
            db.session.add(Membership(user_id=u.id, organization_id=oid, role=role))
            db.session.commit()
            c = app.test_client()
            with c.session_transaction() as s:
                s.update(uid=u.id, oid=oid, csrf="test")
            result.append(c)
        yield result
        db.session.remove()
        db.drop_all()

def payload(**changes):
    return dict(dict(csrf="test", name="Test Brand", colors="#FFFFFF, #171717", typography="Inter", rules="Use approved colors", description="Brand", tone="Clear"), **changes)

def test_brand_lifecycle(clients):
    owner, member, outsider = clients
    assert owner.get("/brands").status_code == 200
    assert owner.get("/brands/new").status_code == 200
    r = owner.post("/brands/new", data=payload())
    assert r.status_code == 302
    b = Brandbook.query.one()
    bid, oid = b.id, b.organization_id
    url = f"/brands/{bid}"
    assert owner.get(url).status_code == 200
    assert member.get(url).status_code == 200
    assert approved_brand_context(oid, bid) is None
    assert owner.post(url+"/status", data=dict(csrf="test", action="approve")).status_code == 302
    assert approved_brand_context(oid, bid)["colors"] == ["#FFFFFF", "#171717"]
    assert owner.post(url+"/edit", data=payload(name="Updated Brand")).status_code == 302
    assert approved_brand_context(oid, bid) is None
    assert owner.post(url+"/status", data=dict(csrf="test", action="archive")).status_code == 302
    assert owner.get("/brands?tab=archived").status_code == 200
    assert owner.post(url+"/status", data=dict(csrf="test", action="restore")).status_code == 302
    assert db.session.get(Brandbook, bid).status == "draft"

def test_brand_permissions(clients):
    owner, member, outsider = clients
    assert owner.post("/brands/new", data=payload()).status_code == 302
    b = Brandbook.query.one()
    url = f"/brands/{b.id}"
    assert member.post("/brands/new", data=payload(name="Forbidden")).status_code == 403
    assert member.post(url+"/edit", data=payload()).status_code == 403
    assert outsider.get(url).status_code == 404
    assert outsider.post(url+"/status", data=dict(csrf="test", action="archive")).status_code == 404
    assert owner.post(url+"/status", data=dict(action="archive")).status_code == 400

def test_invalid_and_duplicate_brands(clients):
    owner, _, _ = clients
    assert owner.post("/brands/new", data=payload(colors="invalid")).status_code == 400
    assert Brandbook.query.count() == 0
    assert owner.post("/brands/new", data=payload()).status_code == 302
    assert owner.post("/brands/new", data=payload()).status_code == 400
    assert Brandbook.query.count() == 1
