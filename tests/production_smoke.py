"""CI-only real HTTP process and PostgreSQL checks; no AI request or real secrets."""
import re
import time
import httpx
from app import create_app
from extensions import db
from services.security import consume_limit
from models import Organization, User

def main():
    with httpx.Client(base_url="http://127.0.0.1:8001",timeout=3,trust_env=False) as client:
        for i in range(40):
            try:
                if client.get("/health").status_code==200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Gunicorn failed to become ready")
        # Browser checks HTTPS cookies separately; production test_client operates inside
        # the application so it can also exercise CSRF and secure sessions on HTTPS.
        response=client.get("/register")
        assert response.status_code==200
        assert "Secure" in response.headers["Set-Cookie"]
        assert "HttpOnly" in response.headers["Set-Cookie"]
        assert 'name="edition"' not in response.text

    app=create_app()
    with app.app_context():
        assert db.session.get_bind().dialect.name=="postgresql"
        c=app.test_client()
        r=c.get("/register",base_url="https://test.local")
        csrf=re.search(rb'name="csrf" value="([^"]+)"',r.data).group(1).decode()
        r=c.post("/register",base_url="https://test.local",data=dict(csrf=csrf,
            name="CI User", email="ci@example.com", password="ci-test-password",
            company="CI Company", edition="lite"))
        assert r.status_code==302, (r.status_code, r.get_data(as_text=True)[-4000:])
        assert Organization.query.filter_by(name="CI Company").one().edition=="full"
        assert User.query.filter_by(email="ci@example.com").count()==1
        assert c.get("/",base_url="https://test.local").status_code==200
        assert consume_limit("smoke","test",2,600)
        assert consume_limit("smoke","test",2,600)
        assert not consume_limit("smoke","test",2,600)
        print("Production smoke passed: Gunicorn, PostgreSQL, migrations, cookies, server-assigned full workspace, rate limit.")

if __name__=="__main__":
    main()
