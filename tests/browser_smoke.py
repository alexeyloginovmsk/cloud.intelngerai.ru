"""Browser smoke test with synthetic data; invoked by CI, not a runtime dependency."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import shutil
from werkzeug.serving import make_server
from playwright.sync_api import sync_playwright, expect
from app import create_app
from extensions import db
from models import User, Membership, Organization, Project
from services.ai.gateway import LocalAI

def main():
    with TemporaryDirectory() as tmp:
        app=create_app(dict(TESTING=True,APP_ENV="development",SECRET_KEY="browser-test-only",
            SQLALCHEMY_DATABASE_URI="sqlite:///"+str(Path(tmp)/"browser.db"),AI_MODE="local"))
        with app.app_context():
            db.create_all()
            user=User(name="Browser Test",email="browser@example.com",theme="dark")
            user.set_password("browser-test-password")
            full=Organization(name="First workspace",edition="full")
            lite=Organization(name="Second workspace",edition="lite")
            db.session.add_all([user,full,lite]);db.session.flush()
            db.session.add_all([Membership(user_id=user.id,organization_id=full.id,role="owner"),
                Membership(user_id=user.id,organization_id=lite.id,role="member"),
                Project(name="Browser project",organization_id=full.id)])
            db.session.commit()
        original=LocalAI.available
        LocalAI.available=lambda self:True
        server=make_server("127.0.0.1",0,app,threaded=True)
        worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        base=f"http://127.0.0.1:{server.server_port}"
        try:
            with sync_playwright() as playwright:
                chrome=shutil.which("google-chrome") or shutil.which("google-chrome-stable")
                browser=playwright.chromium.launch(executable_path=chrome,args=["--no-sandbox"])
                page=browser.new_page(viewport={"width":1440,"height":900})
                errors=[]
                page.on("pageerror",lambda error:errors.append(str(error)))
                page.route("https://fonts.googleapis.com/**",lambda route:route.abort())
                page.goto(base+"/login",wait_until="domcontentloaded")
                page.locator('input[name=email]').fill("browser@example.com")
                page.locator('input[name=password]').fill("browser-test-password")
                page.locator('button[type=submit]').click()
                expect(page.locator("html")).to_have_attribute("data-edition","full")
                expect(page.locator(".app-sidebar .avatar")).to_have_count(1)
                expect(page.locator(".app-topbar .avatar")).to_have_count(0)
                expect(page.locator(".overview-project")).to_contain_text("Browser project")
                expect(page.locator("[data-connection-label]")).to_have_text("Доступна")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator(".app-nav [data-open-settings]").click()
                page.locator('[data-settings-tab="members"]').click()
                expect(page.locator('#settings [data-team="members"]')).to_contain_text("Владелец")
                page.locator('[data-settings-tab="invites"]').click()
                expect(page.locator('#settings [data-team="invites"]')).to_be_visible()
                page.locator('[data-settings-tab="organization"]').click()
                expect(page.locator('#settings [data-team="edition"]')).to_be_visible()
                page.locator("#settings-switch").click()
                expect(page.locator("#organization-switcher")).to_be_visible()
                page.keyboard.press("Escape")
                page.locator("#close-settings").click()
                expect(page.locator("#settings")).not_to_be_visible()
                page.locator("#sidebar-collapse").click()
                expect(page.locator(".shell.sidebar-collapsed")).to_have_count(1)
                page.locator("#sidebar-collapse").click()
                page.locator("#search-open").click()
                page.locator("#search").fill("Browser project")
                expect(page.locator("#search-results")).to_contain_text("Browser project")
                page.keyboard.press("Escape")
                expect(page.locator("#workspace-search-dialog")).not_to_be_visible()
                page.locator("#org-switcher-open").click()
                expect(page.locator("#organization-switcher")).to_be_visible()
                page.locator("#organization-switcher").get_by_text("Second workspace",exact=True).click()
                expect(page.locator("html")).to_have_attribute("data-edition","lite")
                expect(page.locator(".overview-page")).not_to_contain_text("Browser project")
                expect(page.locator(".setup-section")).to_have_count(0)
                page.set_viewport_size({"width":390,"height":844})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator("#menu-toggle").click()
                expect(page.locator("#app-sidebar")).to_be_visible()
                page.locator("#org-switcher-open").click()
                expect(page.locator("#organization-switcher")).to_be_visible()
                page.keyboard.press("Escape")
                expect(page.locator("#organization-switcher")).not_to_be_visible()
                page.locator("#menu-close").click()
                expect(page.locator("#app-sidebar")).not_to_be_visible()
                assert not errors,errors
                browser.close()
            print("Browser smoke passed: desktop, responsive mobile, live search, model status, organization switch and Lite.")
        finally:
            LocalAI.available=original
            server.shutdown()
            worker.join(timeout=5)

if __name__=="__main__":
    main()
