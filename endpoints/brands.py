import re
from datetime import datetime
from flask import abort, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import Brandbook, Membership, Organization, User

EDITORS = {"owner", "admin", "designer"}

def get_membership():
    uid, oid = session.get("uid"), session.get("oid")
    if not uid or not oid:
        return None
    return db.session.get(Membership, (uid, oid))

def register_brands(app):
    def context():
        m = get_membership()
        if not m:
            abort(403)
        return m

    def editor(m):
        if m.role not in EDITORS:
            abort(403)

    def find(m, brand_id):
        b = Brandbook.query.filter_by(id=brand_id, organization_id=m.organization_id).first()
        if b is None:
            abort(404)
        return b

    def page(m, selected=None, editing=False, creating=False, error=None):
        tab = request.args.get("tab", "active")
        if tab not in ("active", "archived"):
            tab = "active"
        query = Brandbook.query.filter_by(organization_id=m.organization_id)
        query = query.filter(Brandbook.status == "archived" if tab == "archived" else Brandbook.status != "archived")
        return render_template("workspace.html", section="brands",
            user=db.session.get(User, m.user_id), org=db.session.get(Organization, m.organization_id),
            membership=m, brands=query.order_by(Brandbook.updated_at.desc(), Brandbook.id.desc()).all(),
            selected=selected, editing=editing, creating=creating, tab=tab, brand_error=error,
            can_edit=m.role in EDITORS, values=request.form if error else None)

    def fields():
        name = request.form.get("name", "").strip()
        desc = request.form.get("description", "").strip()
        raw_colors = request.form.get("colors", "").strip()
        typography = request.form.get("typography", "").strip()
        rules = request.form.get("rules", "").strip()
        tone = request.form.get("tone", "").strip()
        colors = list(dict.fromkeys(c.upper() for c in re.split(r"[,\s;]+", raw_colors) if c))
        if not 1 <= len(name) <= 120 or len(desc)>1000 or len(typography)>1000 or len(tone)>1000 or len(rules)>12000:
            raise ValueError("Проверьте длину полей.")
        if len(raw_colors)>500 or len(colors)>16 or any(not re.fullmatch(r"#[0-9A-F]{6}", c) for c in colors):
            raise ValueError("Введите до 16 цветов в формате #RRGGBB.")
        return dict(name=name, description=desc, colors=colors, typography=typography, rules=rules, tone=tone)

    @app.get("/brands")
    def brands_index():
        m = get_membership()
        if not m:
            return redirect("/login")
        return page(m)

    @app.route("/brands/new", methods=["GET","POST"])
    def brand_new():
        m = context()
        editor(m)
        if request.method == "GET":
            return page(m, creating=True, editing=True)
        try:
            b = Brandbook(organization_id=m.organization_id, status="draft", **fields())
            db.session.add(b)
            db.session.commit()
            return redirect(url_for("brand_detail", brand_id=b.id))
        except (ValueError, IntegrityError) as exc:
            db.session.rollback()
            return page(m, creating=True, editing=True, error=str(exc) if isinstance(exc, ValueError) else "Брендбук с таким названием уже существует."), 400

    @app.get("/brands/<int:brand_id>")
    def brand_detail(brand_id):
        m = context()
        b = find(m, brand_id)
        return page(m, selected=b)

    @app.route("/brands/<int:brand_id>/edit", methods=["GET","POST"])
    def brand_edit(brand_id):
        m = context()
        editor(m)
        b = find(m, brand_id)
        if b.status == "archived":
            abort(409)
        if request.method == "GET":
            return page(m, selected=b, editing=True)
        try:
            for key, value in fields().items():
                setattr(b, key, value)
            b.status = "draft"
            b.updated_at = datetime.utcnow()
            db.session.commit()
            return redirect(url_for("brand_detail", brand_id=b.id))
        except (ValueError, IntegrityError) as exc:
            db.session.rollback()
            return page(m, selected=b, editing=True, error=str(exc) if isinstance(exc, ValueError) else "Брендбук с таким названием уже существует."), 400

    @app.post("/brands/<int:brand_id>/status")
    def brand_status(brand_id):
        m = context()
        editor(m)
        b = find(m, brand_id)
        action = request.form.get("action")
        if action == "approve" and b.status == "draft":
            if not (b.colors and b.typography and b.rules):
                flash("Для утверждения заполните цвета, типографику и правила.", "brand")
                return redirect(url_for("brand_detail", brand_id=b.id))
            b.status = "approved"
        elif action == "archive" and b.status != "archived":
            b.status = "archived"
        elif action == "restore" and b.status == "archived":
            b.status = "draft"
        else:
            abort(400)
        b.updated_at = datetime.utcnow()
        db.session.commit()
        return redirect(url_for("brand_detail", brand_id=b.id, tab="archived" if b.status=="archived" else "active"))
