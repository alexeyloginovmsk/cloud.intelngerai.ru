from io import BytesIO
import pytest
from app import create_app
from extensions import db
from models import User, Organization, Membership, Asset

@pytest.fixture
def clients():
    app = create_app(dict(TESTING=True, SECRET_KEY="test", SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    with app.app_context():
        db.create_all()
        result = []
        for i in range(3):
            org = Organization(name=f"Org {i}")
            user = User(name="Test", email=f"asset{i}@example.com", password_hash="unused")
            db.session.add_all([org,user])
            db.session.flush()
            db.session.add(Membership(user_id=user.id,organization_id=org.id,role="member" if i==2 else "owner"))
            c = app.test_client()
            with c.session_transaction() as session:
                session.update(uid=user.id,oid=org.id,csrf="test")
            result.append(c)
        db.session.commit()
        yield result
        db.session.remove()
        db.drop_all()

def upload(client, name="brief.txt", data=b"Brand brief"):
    return client.post("/assets/upload", data={"csrf":"test","file":(BytesIO(data),name)})

def test_asset_lifecycle(clients):
    owner, other, member = clients
    assert upload(owner).status_code == 303
    a = Asset.query.one()
    aid = a.id
    assert b"brief.txt" in owner.get("/assets").data
    assert b"brief.txt" not in other.get("/assets").data
    response = owner.get(f"/assets/{aid}/download")
    assert response.data == b"Brand brief"
    assert "attachment" in response.headers["Content-Disposition"]
    assert other.get(f"/assets/{aid}/download").status_code == 404
    assert other.post(f"/assets/{aid}/delete",data={"csrf":"test"}).status_code == 404
    assert upload(member).status_code == 403
    assert owner.post(f"/assets/{aid}/delete",data={"csrf":"test"}).status_code == 303
    assert Asset.query.count() == 0

def test_invalid_files(clients):
    owner = clients[0]
    upload(owner,"bad.exe",b"data")
    upload(owner,"fake.png",b"not an image")
    upload(owner,"bad.pdf",b"not a pdf")
    assert Asset.query.count() == 0
    assert owner.post("/assets/upload",data={"file":(BytesIO(b"data"),"a.txt")}).status_code == 400


def test_artifact_versions(clients):
    from models import Project, AssetVersion
    owner, other, member = clients
    org = Organization.query.filter_by(name="Org 0").one()
    project = Project(organization_id=org.id,name="Design")
    db.session.add(project)
    db.session.commit()
    payload = dict(csrf="test",language="svg",title="Banner",project_id=str(project.id),code="<svg>First</svg>")
    assert other.post("/assets/artifact",data=payload).status_code == 400
    assert member.post("/assets/artifact",data=payload).status_code == 403
    response = owner.post("/assets/artifact",data=payload)
    assert response.status_code == 200
    aid = response.json["id"]
    payload.update(asset_id=str(aid),code="<svg>Second</svg>")
    assert owner.post("/assets/artifact",data=payload).status_code == 200
    versions = owner.get(f"/assets/{aid}/versions").json["versions"]
    assert len(versions) == 2
    vid = versions[-1]["id"]
    assert owner.get(f"/assets/{aid}/versions/{vid}").json["code"] == "<svg>First</svg>"
    assert other.get(f"/assets/{aid}/versions").status_code == 404
    assert other.get(f"/assets/{aid}/versions/{vid}").status_code == 404
    assert owner.get(f"/assets/{aid}/download").data == b"<svg>Second</svg>"
    assert owner.post(f"/assets/{aid}/delete",data={"csrf":"test"}).status_code == 303
    assert AssetVersion.query.count() == 0
