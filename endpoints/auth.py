import hashlib
import secrets
import re
from datetime import datetime, timedelta
from flask import request, session, redirect, render_template, abort, flash, jsonify
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db
from services.ai.providers import public_providers
from models import User, Organization, Membership, Invitation, Brandbook, Project

DUMMY = generate_password_hash(secrets.token_hex(32), method="pbkdf2:sha256:1000000")
def digest(code):
    return hashlib.sha256(code.encode()).hexdigest()

def register_auth(app):
    @app.context_processor
    def csrf_context():
        def csrf_token():
            if "csrf" not in session:
                session["csrf"] = secrets.token_urlsafe(32)
            return session["csrf"]
        return dict(csrf_token=csrf_token)

    @app.before_request
    def csrf_guard():
        if request.method == "POST":
            expected = session.get("csrf", "")
            supplied = request.form.get("csrf", "")
            if not expected or not secrets.compare_digest(expected, supplied):
                if request.endpoint == "avatar_upload":
                    flash("Сессия формы устарела. Обновите страницу и выберите фото снова.", "avatar_error")
                    return redirect("/#settings", code=303)
                abort(400)

    def membership():
        uid = session.get("uid")
        oid = session.get("oid")
        return db.session.get(Membership, (uid, oid)) if uid and oid else None

    @app.get("/")
    def index():
        m = membership()
        if not m:
            return redirect("/login")
        return render_template("workspace.html", user=db.session.get(User,m.user_id),
                               org=db.session.get(Organization,m.organization_id), membership=m,
                               home_providers=public_providers(),
                               home_projects=Project.query.filter(Project.organization_id==m.organization_id, Project.status!="archived").order_by(Project.name).all(),
                               home_brands=Brandbook.query.filter_by(organization_id=m.organization_id,status="approved").order_by(Brandbook.name).all(),
                               recent_projects=Project.query.filter(Project.organization_id==m.organization_id, Project.status!='archived').order_by(Project.updated_at.desc()).limit(5).all(),
                               brand_count=Brandbook.query.filter(Brandbook.organization_id==m.organization_id, Brandbook.status!='archived').count())

    @app.get("/about")
    def about_index():
        m = membership()
        if not m:
            return redirect("/login")
        return render_template("workspace.html", section="about",
                               user=db.session.get(User,m.user_id),
                               org=db.session.get(Organization,m.organization_id),
                               membership=m, about_year=datetime.utcnow().year)

    @app.get("/workspace/overview")
    def workspace_overview():
        m = membership()
        if not m:
            return jsonify(error="Unauthorized"), 401
        projects = Project.query.filter(Project.organization_id==m.organization_id, Project.status!="archived").order_by(Project.updated_at.desc()).limit(5).all()
        return jsonify(projects=[{"id": p.id, "name": p.name, "status": p.status} for p in projects],
                       brand_count=Brandbook.query.filter(Brandbook.organization_id==m.organization_id, Brandbook.status!="archived").count()), 200, {"Cache-Control":"no-store"}

    @app.route("/login", methods=["GET","POST"])
    def login():
        if request.method == "POST":
            email = request.form.get("email","").strip().lower()
            password = request.form.get("password","")
            u = User.query.filter_by(email=email).first()
            valid = check_password_hash(u.password_hash if u else DUMMY, password[:256])
            if u and valid and len(password)<=256:
                m = Membership.query.filter_by(user_id=u.id).first()
                if m:
                    session.clear()
                    session.update(uid=u.id, oid=m.organization_id)
                    return redirect("/")
            flash("Неверная почта или пароль")
        return render_template("auth.html", mode="login")

    @app.route("/register", methods=["GET","POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("name","").strip()
            email = request.form.get("email","").strip().lower()
            password = request.form.get("password","")
            code = request.form.get("code","").strip()
            company = request.form.get("company","").strip()
            if not (1<=len(name)<=120 and len(email)<=254 and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) and 12<=len(password)<=256 and bool(code)!=bool(company) and len(company)<=120 and len(code)<=128):
                flash("Проверьте данные: пароль от 12 символов, компания или код приглашения.")
            else:
                try:
                    u = User(name=name,email=email)
                    u.set_password(password)
                    db.session.add(u)
                    db.session.flush()
                    if code:
                        inv = Invitation.query.filter_by(digest=digest(code)).first()
                        if not inv or db.session.execute(update(Invitation).where(Invitation.id==inv.id, Invitation.used.is_(False), Invitation.expires_at>datetime.utcnow()).values(used=True)).rowcount != 1:
                            db.session.rollback()
                            flash("Приглашение недействительно или истекло.")
                            return render_template("auth.html", mode="register")
                        oid, role = inv.organization_id, inv.role
                    else:
                        org = Organization(name=company)
                        db.session.add(org)
                        db.session.flush()
                        oid, role = org.id, "owner"
                    uid = u.id
                    db.session.add(Membership(user_id=uid,organization_id=oid,role=role))
                    db.session.commit()
                    session.clear()
                    session.update(uid=uid,oid=oid)
                    return redirect("/")
                except IntegrityError:
                    db.session.rollback()
                    flash("Не удалось создать аккаунт. Проверьте данные.")
        return render_template("auth.html", mode="register")

    @app.post("/invitations")
    def invite():
        m = membership()
        if not m or m.role not in ("owner","admin"):
            abort(403)
        role = request.form.get("role","member")
        if role not in ("designer","member") and not (m.role=="owner" and role=="admin"):
            abort(403)
        code = secrets.token_urlsafe(24)
        db.session.add(Invitation(organization_id=m.organization_id,digest=digest(code),role=role,expires_at=datetime.utcnow()+timedelta(days=7)))
        db.session.commit()
        return render_template("invitation.html", code=code), 201, {"Cache-Control":"no-store"}

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect("/login")
