"""Workspace navigation, real overview and multi-organization tenant isolation."""
import re
from io import BytesIO
from PIL import Image
from models import User, Membership, Organization, Project, Brandbook, Asset
from extensions import db
from tests.test_release import instance, signup, token

def active(client):
    with client.session_transaction() as s:
        return s["oid"]

def test_create_and_switch_workspaces(instance):
    c = instance.test_client()
    signup(c,"multi@example.com","First",edition="full")
    first = active(c)
    uid = User.query.one().id
    db.session.add(Project(name="Only First",organization_id=first))
    db.session.commit()
    old_csrf = token(c)
    assert c.post("/organizations/create",data=dict(csrf=old_csrf,name="Second",edition="lite")).status_code==303
    second = active(c)
    assert first!=second
    assert User.query.count()==1
    assert db.session.get(Membership,(uid,second)).role=="owner"
    assert db.session.get(Organization,second).edition=="lite"
    response = c.get("/")
    assert b'data-edition="lite"' in response.data
    assert b"Only First" not in response.data
    assert b"First" in response.data # only the accessible organizations list
    assert c.post("/organizations/switch",data=dict(csrf=old_csrf,organization_id=first)).status_code==400
    assert c.post("/organizations/switch",data=dict(csrf=token(c),organization_id=first)).status_code==303
    assert active(c)==first
    assert b"Only First" in c.get("/").data
    assert b'data-edition="full"' in c.get("/").data
    other = instance.test_client()
    signup(other,"private@example.com","Private")
    private = active(other)
    assert c.post("/organizations/switch",data=dict(csrf=token(c),organization_id=private)).status_code==403
    assert active(c)==first
    assert b"Private" not in c.get("/").data
    assert c.post("/organizations/create",data=dict(csrf=token(c),name="Invalid",edition="wrong")).status_code==303
    assert Organization.query.count()==3
    assert b"Invalid" not in c.get("/").data

def test_join_existing_account_preserves_role_and_invitation_once(instance):
    owner, member, outsider = (instance.test_client() for i in range(3))
    signup(owner,"inviter@example.com","Target",edition="lite")
    target = active(owner)
    signup(member,"invitee@example.com","Own",edition="full")
    original=active(member)
    signup(outsider,"third@example.com","Other")
    response=owner.post("/invitations",data=dict(csrf=token(owner),role="designer"))
    code=re.search(rb"<code>([^<]+)</code>",response.data).group(1).decode()
    response=member.post("/organizations/join",data=dict(csrf=token(member),code=code))
    assert response.status_code==303
    assert active(member)==target
    uid=User.query.filter_by(email="invitee@example.com").one().id
    assert db.session.get(Membership,(uid,target)).role=="designer"
    assert b'data-edition="lite"' in member.get("/").data
    assert member.post("/team/edition",data=dict(csrf=token(member),edition="full")).status_code==403
    assert outsider.post("/organizations/join",data=dict(csrf=token(outsider),code=code)).status_code==303
    assert active(outsider)!=target
    assert db.session.get(Membership,(uid,original)).role=="owner"
    assert User.query.count()==3
    assert member.post("/organizations/switch",data=dict(csrf=token(member),organization_id=original)).status_code==303
    assert b'data-edition="full"' in member.get("/").data

def test_overview_search_materials_and_thumbnail(instance):
    own, other = instance.test_client(),instance.test_client()
    signup(own,"preview@example.com","Coverage")
    oid=active(own)
    project=Project(name="Brand poster",organization_id=oid,status="active")
    brand=Brandbook(name="Brand rules",organization_id=oid,status="approved",colors=["#111111","#FAFAFA"])
    db.session.add_all([project,brand])
    db.session.commit()
    raw=BytesIO()
    Image.new("RGB",(640,360),"#334455").save(raw,format="PNG")
    assert own.post("/assets/upload",data=dict(csrf=token(own),project_id=str(project.id),file=(BytesIO(raw.getvalue()),"Brand artwork.png"))).status_code==303
    assert own.post("/assets/upload",data=dict(csrf=token(own),file=(BytesIO(b"brief"),"Brand brief.txt"))).status_code==303
    image=Asset.query.filter_by(name="Brand artwork.png").one()
    text=Asset.query.filter_by(name="Brand brief.txt").one()
    aid=image.id
    page=own.get("/")
    assert page.status_code==200
    assert b'Brand poster' in page.data and b'Brand artwork.png' in page.data and b'#FAFAFA' in page.data
    assert f'/assets/{aid}/thumbnail'.encode() in page.data
    assert page.data.count(b'class="plain profile"')==1
    assert b'org-switcher-open' in page.data and b'workspace-search-dialog' in page.data
    assert len(own.get("/workspace/search?q=Brand").json["results"])==4
    response=own.get(f"/assets/{aid}/thumbnail")
    assert response.status_code==200 and response.mimetype=="image/jpeg"
    assert Image.open(BytesIO(response.data)).size in ((360,202),(360,203))
    assert own.get(f"/assets/{text.id}/thumbnail").status_code==404
    signup(other,"unrelated@example.com","Private")
    assert other.get("/workspace/search?q=Brand").json=={"results":[]}
    assert other.get(f"/assets/{aid}/thumbnail").status_code==404
    assert b'Brand artwork.png' not in other.get("/").data

def test_integrations_do_not_disclose_secrets(instance):
    instance.config.update(AI_MODE="both",AI_REMOTE_BASE_URL="https://example.com/v1",
        AI_REMOTE_API_KEY="test-private-api-key",AI_REMOTE_MODELS="test-remote")
    c=instance.test_client()
    assert c.get("/integrations").status_code==302
    assert c.get("/workspace/search?q=x").status_code==401
    signup(c,"integration@example.com","Integrations")
    page=c.get("/integrations")
    assert page.status_code==200
    assert b'test-remote' in page.data and b'data-provider="remote"' in page.data
    assert b'test-private-api-key' not in page.data
    assert b'https://example.com/v1' not in page.data
