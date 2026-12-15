from datetime import datetime
from flask import abort, redirect, render_template, request, url_for
from extensions import db
from models import Project, Brandbook, User, Organization
from endpoints.brands import get_membership, EDITORS

STATUSES = {"draft":"Черновик", "active":"В работе", "review":"На согласовании", "done":"Завершён", "archived":"В архиве"}

def register_projects(app):
    def context(write=False):
        m = get_membership()
        if not m or (write and m.role not in EDITORS):
            abort(403)
        return m

    def find(m, pid):
        p = Project.query.filter_by(id=pid, organization_id=m.organization_id).first()
        if p is None:
            abort(404)
        return p

    def page(m, selected=None, editing=False, error=None):
        status = request.args.get("status", "all")
        q = request.args.get("q", "").strip()[:120]
        query = Project.query.filter_by(organization_id=m.organization_id)
        if status in STATUSES:
            query = query.filter_by(status=status)
        else:
            status = "all"
            query = query.filter(Project.status != "archived")
        if q:
            query = query.filter(Project.name.icontains(q, autoescape=True))
        brands = Brandbook.query.filter_by(organization_id=m.organization_id).order_by(Brandbook.name).all()
        return render_template("workspace.html", section="projects", user=db.session.get(User,m.user_id),
            org=db.session.get(Organization,m.organization_id), membership=m,
            projects=query.order_by(Project.updated_at.desc(), Project.id.desc()).all(),
            selected=selected, editing=editing, project_error=error, statuses=STATUSES,
            project_status=status, project_q=q, project_brands=brands, brand_names={b.id:b.name for b in brands},
            can_edit=m.role in EDITORS, values=request.form if error else None)

    def fields(m, existing=None):
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "draft")
        raw = request.form.get("brand_id", "")
        if not 1<=len(name)<=120 or len(description)>12000 or status not in STATUSES or status=="archived":
            raise ValueError("Проверьте название, описание и статус.")
        brand_id = None
        if raw:
            if not raw.isascii() or not raw.isdecimal() or len(raw)>10 or int(raw)>2147483647:
                raise ValueError("Некорректный брендбук.")
            brand_id = int(raw)
            b = Brandbook.query.filter_by(id=brand_id, organization_id=m.organization_id).first()
            if not b or (b.status=="archived" and (existing is None or existing.brand_id!=brand_id)):
                raise ValueError("Брендбук недоступен.")
        return dict(name=name,description=description,status=status,brand_id=brand_id)

    @app.get("/projects")
    def projects_index():
        m = get_membership()
        return page(m) if m else redirect("/login")

    @app.route("/projects/new", methods=["GET","POST"])
    def project_new():
        m = context(True)
        if request.method=="GET":
            return page(m,editing=True)
        try:
            p = Project(organization_id=m.organization_id, **fields(m))
        except ValueError as exc:
            return page(m,editing=True,error=str(exc)),400
        db.session.add(p)
        db.session.commit()
        return redirect(url_for("project_detail",pid=p.id))

    @app.get("/projects/<int:pid>")
    def project_detail(pid):
        m = context()
        return page(m,selected=find(m,pid))

    @app.route("/projects/<int:pid>/edit", methods=["GET","POST"])
    def project_edit(pid):
        m = context(True)
        p = find(m,pid)
        if p.status=="archived":
            abort(409)
        if request.method=="GET":
            return page(m,selected=p,editing=True)
        try:
            data = fields(m,p)
        except ValueError as exc:
            return page(m,selected=p,editing=True,error=str(exc)),400
        for key,value in data.items():
            setattr(p,key,value)
        p.updated_at=datetime.utcnow()
        db.session.commit()
        return redirect(url_for("project_detail",pid=p.id))

    @app.post("/projects/<int:pid>/archive")
    def project_archive(pid):
        m = context(True)
        p = find(m,pid)
        p.status = "draft" if p.status=="archived" else "archived"
        p.updated_at=datetime.utcnow()
        db.session.commit()
        return redirect(url_for("project_detail",pid=p.id,status=p.status))
