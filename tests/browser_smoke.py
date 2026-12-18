"""Browser smoke test with synthetic data; invoked by CI, not a runtime dependency."""
from pathlib import Path
from io import BytesIO
from PIL import Image
from tempfile import TemporaryDirectory
from threading import Thread
import shutil
import re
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
            second=Organization(name="Second workspace",edition="full")
            db.session.add_all([user,full,second]);db.session.flush()
            db.session.add_all([Membership(user_id=user.id,organization_id=full.id,role="owner"),
                Membership(user_id=user.id,organization_id=second.id,role="member"),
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
                page.evaluate('document.fonts.load(\"400 22px Material Symbols Rounded\", \"close\")')
                assert page.evaluate("Array.from(document.fonts).some(f => f.family.includes('Material Symbols Rounded') && f.status === 'loaded')")
                expect(page.locator(".app-sidebar .avatar")).to_have_count(1)
                expect(page.locator(".app-topbar .avatar")).to_have_count(0)
                expect(page.locator(".overview-project")).to_contain_text("Browser project")
                expect(page.locator(".compact-overview .launch, .compact-overview .summary-links")).to_have_count(0)
                home_actions = page.locator(".overview-heading-actions")
                expect(home_actions.get_by_role("link", name="Новый проект")).to_be_visible()
                home_actions.get_by_role("link", name="Открыть AI Studio").click()
                expect(page).to_have_url(re.compile(r"/studio/?$"))
                page.go_back()
                page.locator(".overview-project").click()
                expect(page.locator("main")).to_contain_text("Browser project")
                page.go_back()
                expect(page.locator("[data-connection-label]")).to_have_text("Доступна")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator(".app-nav [data-open-settings]").click()
                expect(page.locator('#settings')).to_be_visible()
                expect(page.locator('#close-settings')).to_be_focused()
                expect(page.locator('#avatar-save')).not_to_be_visible()
                page.locator('#avatar-file').set_input_files({"name":"invalid.txt","mimeType":"text/plain","buffer":b"invalid"})
                expect(page.locator('#avatar-save')).to_be_disabled()
                expect(page.locator('#photo-status')).to_have_class("danger")
                page.locator('#avatar-file').set_input_files([])
                expect(page.locator('#avatar-save')).not_to_be_visible()
                photo=BytesIO()
                Image.new("RGB",(32,32),"#416078").save(photo,format="PNG")
                page.locator('#avatar-file').set_input_files({"name":"profile.png","mimeType":"image/png","buffer":photo.getvalue()})
                expect(page.locator('#avatar-save')).to_be_enabled()
                page.locator('#avatar-save').click()
                expect(page.locator('#settings .profile-identity img.avatar')).to_be_visible()
                page.locator('[data-settings-tab="members"]').click()
                expect(page.locator('#settings [data-team="members"]')).to_contain_text("Владелец")
                page.locator('[data-settings-tab="invites"]').click()
                expect(page.locator('#settings [data-team="invites"]')).to_be_visible()
                page.locator('#settings [data-team="invites"] button.primary').click()
                expect(page.locator('#invite-code code')).to_have_text(re.compile(r"^[A-Za-z0-9_-]+$"))
                page.locator('#copy-invite').click()
                expect(page.locator('#invite-copy-status')).to_have_text(re.compile("Код (скопирован|выделен)"))
                page.locator('.invite-back').click()
                page.goto(base+"/")
                page.locator(".app-nav [data-open-settings]").click()
                page.locator('[data-settings-tab="organization"]').click()
                expect(page.locator('#settings [data-team="edition"]')).to_have_count(0)
                expect(page.locator('[name="edition"]')).to_have_count(0)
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
                expect(page.locator("html")).to_have_attribute("data-edition","full")
                expect(page.locator(".overview-page")).not_to_contain_text("Browser project")
                expect(page.locator(".setup-section")).to_have_count(1)
                expect(page.locator(".overview-heading-actions").get_by_role("link", name="Новый проект")).to_have_count(0)
                expect(page.locator(".overview-brand")).to_contain_text("Открыть брендбуки")
                page.wait_for_timeout(350)
                page.set_viewport_size({"width":390,"height":844})
                expect(page.locator(".overview-heading-actions").get_by_role("link", name="Открыть AI Studio")).to_be_in_viewport()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.locator("#menu-toggle").click()
                expect(page.locator("#app-sidebar")).to_be_visible()
                page.locator("#org-switcher-open").click()
                expect(page.locator("#organization-switcher")).to_be_visible()
                page.keyboard.press("Escape")
                expect(page.locator("#organization-switcher")).not_to_be_visible()
                page.locator("#menu-close").click()
                expect(page.locator("#app-sidebar")).not_to_be_visible()
                # Check all primary routes with external font requests blocked.
                for route in ["/","/studio","/projects","/brands","/assets","/team","/integrations","/about"]:
                    response=page.goto(base+route)
                    assert response.status == 200
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), route
                page.goto(base+"/")
                page.locator("#menu-toggle").click()
                page.locator(".app-nav [data-open-settings]").click()
                expect(page.locator("#settings-menu")).to_be_visible()
                page.locator("#settings-menu").select_option("members")
                expect(page.locator('#settings [data-team="members"]')).to_be_visible()
                page.keyboard.press("Escape")
                expect(page.locator("#settings")).not_to_be_visible()
                assert not errors,errors
                browser.close()
            print("Browser smoke passed: desktop, responsive mobile, live search, model status, organization switching and profile.")
        finally:
            LocalAI.available=original
            server.shutdown()
            worker.join(timeout=5)

if __name__=="__main__":
    main()
