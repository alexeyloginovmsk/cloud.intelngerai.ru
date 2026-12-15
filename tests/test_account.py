import io
from PIL import Image
from app import create_app
from extensions import db
from models import User, Organization, Membership

def test_account_lifecycle():
    app=create_app(dict(TESTING=True,SECRET_KEY="test",SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"))
    with app.app_context():
        db.create_all()
        u=User(name="A",email="a@example.com",password_hash="unused")
        o=Organization(name="Company")
        db.session.add_all([u,o]);db.session.flush()
        db.session.add(Membership(user_id=u.id,organization_id=o.id,role="owner"));db.session.commit()
        c=app.test_client()
        with c.session_transaction() as s:
            s.update(uid=u.id,oid=o.id,csrf="test")
        assert c.post("/account/profile",data=dict(csrf="test",name="New",bio="Bio")).status_code==302
        assert db.session.get(User,u.id).name=="New"
        b=io.BytesIO();Image.new("RGB",(30,40)).save(b,"PNG");b.seek(0)
        assert c.post("/account/avatar",data=dict(csrf="test",avatar=(b,"test.png"))).status_code==302
        assert c.get("/account/avatar").mimetype=="image/jpeg"
        assert app.test_client().get("/account/avatar").status_code==403
        assert c.post("/account/avatar/delete",data=dict(csrf="test")).status_code==302
        assert c.get("/account/avatar").status_code==404
        assert c.post("/account/theme",data=dict(csrf="test",theme="dark")).status_code==302
        assert db.session.get(User,u.id).theme=="dark"
        assert c.post("/account/profile",data=dict(name="bad")).status_code==400
