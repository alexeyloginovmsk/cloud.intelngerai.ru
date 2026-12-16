from io import BytesIO
from pathlib import PurePath
from flask import abort, flash, redirect, render_template, request, send_file, url_for
from PIL import Image, UnidentifiedImageError
from extensions import db
from endpoints.brands import get_membership, EDITORS
from models import Asset, Project, Brandbook, User, Organization

MAX_SIZE = 5 * 1024 * 1024
MIMES = {".txt": "text/plain", ".md": "text/markdown", ".svg": "image/svg+xml",
         ".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg", ".webp": "image/webp", ".html": "text/html"}

def validate_file(name, data):
    ext = PurePath(name).suffix.lower()
    if ext not in MIMES or not 0 < len(data) <= MAX_SIZE:
        raise ValueError("Недопустимый формат или размер файла (до 5 МиБ).")
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        try:
            with Image.open(BytesIO(data)) as img:
                expected = {".png":"PNG", ".jpg":"JPEG", ".jpeg":"JPEG", ".webp":"WEBP"}[ext]
                if img.format != expected or img.width * img.height > 25_000_000:
                    raise ValueError("Недопустимое изображение.")
                img.verify()
        except (OSError, Image.DecompressionBombError, UnidentifiedImageError):
            raise ValueError("Повреждённое изображение.")
    elif ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Некорректный PDF.")
    else:
        try:
            value = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("Текстовые файлы должны быть в UTF-8.")
        if "\x00" in value or (ext == ".svg" and "<svg" not in value[:4096].lower()):
            raise ValueError("Некорректный текстовый файл.")
    return MIMES[ext]

def register_assets(app):
    def membership(write=False):
        m = get_membership()
        if not m or (write and m.role not in EDITORS):
            abort(403)
        return m

    def find(m, aid):
        a = Asset.query.filter_by(id=aid, organization_id=m.organization_id).first()
        if a is None:
            abort(404)
        return a

    def linked(model, raw, m):
        if not raw:
            return None
        if not raw.isascii() or not raw.isdecimal() or len(raw)>10 or int(raw)>2147483647:
            raise ValueError("Некорректный контекст.")
        item = model.query.filter_by(id=int(raw), organization_id=m.organization_id).first()
        if item is None or item.status == "archived":
            raise ValueError("Контекст недоступен.")
        return item

    @app.get("/assets")
    def assets_index():
        m = get_membership()
        if not m:
            return redirect("/login")
        q = request.args.get("q", "").strip()[:120]
        query = Asset.query.filter_by(organization_id=m.organization_id)
        if q:
            query = query.filter(Asset.name.icontains(q, autoescape=True))
        project_id = request.args.get("project_id", type=int)
        brand_id = request.args.get("brand_id", type=int)
        if project_id:
            query = query.filter_by(project_id=project_id)
        if brand_id:
            query = query.filter_by(brand_id=brand_id)
        projects = Project.query.filter_by(organization_id=m.organization_id).all()
        brands = Brandbook.query.filter_by(organization_id=m.organization_id).all()
        return render_template("workspace.html", section="assets", user=db.session.get(User,m.user_id),
            org=db.session.get(Organization,m.organization_id), membership=m,
            assets=query.order_by(Asset.id.desc()).limit(200).all(), asset_q=q,
            asset_projects=projects, asset_brands=brands, asset_project_id=project_id, asset_brand_id=brand_id,
            project_names={p.id:p.name for p in projects}, brand_names={b.id:b.name for b in brands},
            can_edit=m.role in EDITORS)

    @app.post("/assets/upload")
    def asset_upload():
        m = membership(True)
        try:
            file = request.files.get("file")
            if file is None:
                raise ValueError("Выберите файл.")
            name = (file.filename or "").replace("\\", "/").split("/")[-1].strip()
            if not name or len(name)>200 or any(ord(c)<32 or ord(c)==127 for c in name):
                raise ValueError("Некорректное имя файла.")
            data = file.stream.read(MAX_SIZE+1)
            mime = validate_file(name, data)
            project = linked(Project, request.form.get("project_id",""), m)
            brand = linked(Brandbook, request.form.get("brand_id",""), m)
            if project and project.brand_id:
                if brand and brand.id != project.brand_id:
                    raise ValueError("Брендбук не соответствует проекту.")
                brand = linked(Brandbook, str(project.brand_id), m)
            a = Asset(organization_id=m.organization_id,user_id=m.user_id,
                      project_id=project.id if project else None,brand_id=brand.id if brand else None,
                      name=name,mime=mime,size=len(data),data=data)
            db.session.add(a)
            db.session.commit()
            flash("Материал загружен.", "asset")
        except ValueError as exc:
            flash(str(exc), "asset_error")
        return redirect(url_for("assets_index"), code=303)

    @app.get("/assets/<int:aid>/download")
    def asset_download(aid):
        a = find(membership(), aid)
        response = send_file(BytesIO(a.data), mimetype="application/octet-stream",
                             as_attachment=True, download_name=a.name, max_age=0)
        response.headers.update({"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff",
                                 "Content-Security-Policy":"default-src 'none'; sandbox"})
        return response

    @app.post("/assets/<int:aid>/delete")
    def asset_delete(aid):
        a = find(membership(True), aid)
        db.session.delete(a)
        db.session.commit()
        return redirect(url_for("assets_index"), code=303)
