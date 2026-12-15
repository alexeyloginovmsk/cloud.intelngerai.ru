import pytest
from app import create_app
from extensions import db
from models import User, Organization, Membership, Brandbook, Project

@pytest.fixture
def clients():
    app = create_app(dict(TESTING=True, SECRET_KEY="test", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    with app.app_context():
        db.create_all()
        a,b = Organization(name="A"),Organization(name="B")
        db.session.add_all([a,b]);db.session.flush()
        result=[]
        for i,(org,role) in enumerate(((a,"owner"),(a,"member"),(b,"owner"))):
            u=User(name="Tester",email=f"project{i}@example.com",password_hash="unused")
            db.session.add(u);db.session.flush()
            db.session.add(Membership(user_id=u.id,organization_id=org.id,role=role))
            c=app.test_client()
            with c.session_transaction() as s:
                s.update(uid=u.id,oid=org.id,csrf="test")
            result.append(c)
        db.session.add_all([Brandbook(name="A Brand",organization_id=a.id),Brandbook(name="B Brand",organization_id=b.id)])
        db.session.commit()
        yield result
        db.session.remove()
        db.drop_all()

def payload(**changes):
    return dict(dict(csrf="test",name="Campaign",description="Design brief",status="active",brand_id=""),**changes)

def test_project_lifecycle(clients):
    owner,member,outsider=clients
    brand=Brandbook.query.filter_by(name="A Brand").one()
    assert owner.get("/projects").status_code==200
    assert owner.get("/projects/new").status_code==200
    assert owner.post("/projects/new",data=payload(brand_id=str(brand.id))).status_code==302
    p=Project.query.one()
    url=f"/projects/{p.id}"
    assert p.brand_id==brand.id
    assert member.get(url).status_code==200
    assert b"Campaign" in owner.get("/").data
    assert b"Campaign" in owner.get("/projects?q=Campaign").data
    assert b"Campaign" not in owner.get("/projects?q=Nonexistent").data
    assert owner.post(url+"/edit",data=payload(name="Updated",status="review")).status_code==302
    assert Project.query.one().status=="review"
    assert owner.post(url+"/archive",data=dict(csrf="test")).status_code==302
    assert owner.post(url+"/edit",data=payload()).status_code==409
    assert owner.post(url+"/archive",data=dict(csrf="test")).status_code==302
    assert Project.query.one().status=="draft"

def test_project_permissions(clients):
    owner,member,outsider=clients
    assert owner.post("/projects/new",data=payload()).status_code==302
    url=f"/projects/{Project.query.one().id}"
    assert member.post("/projects/new",data=payload()).status_code==403
    assert member.post(url+"/edit",data=payload()).status_code==403
    assert outsider.get(url).status_code==404
    assert outsider.post(url+"/archive",data=dict(csrf="test")).status_code==404
    assert owner.post(url+"/archive",data={}).status_code==400

def test_project_validation(clients):
    owner,_,_=clients
    foreign=Brandbook.query.filter_by(name="B Brand").one()
    assert owner.post("/projects/new",data=payload(brand_id=str(foreign.id))).status_code==400
    assert owner.post("/projects/new",data=payload(status="invalid")).status_code==400
    assert owner.post("/projects/new",data=payload(name="")).status_code==400
    assert Project.query.count()==0
