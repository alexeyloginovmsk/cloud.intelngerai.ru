from io import BytesIO
from pathlib import PurePath
from flask import abort, flash, redirect, render_template, request, send_file, url_for, jsonify
from PIL import Image, UnidentifiedImageError
from extensions import db
from services.security import require_full, consume_limit
from endpoints.brands import get_membership, EDITORS
from models import Asset, AssetVersion, Project, Brandbook, User, Organization, StudioChat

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

    @app.get("/assets/<int:aid>/thumbnail")
    def asset_thumbnail(aid):
        m = membership()
        asset = find(m,aid)
        if asset.mime not in ("image/png","image/jpeg","image/webp"):
            abort(404)
        try:
            with Image.open(BytesIO(asset.data)) as image:
                if image.width * image.height > 25_000_000:
                    abort(404)
                image.thumbnail((360,220))
                output = BytesIO()
                image.convert("RGB").save(output,format="JPEG",quality=82)
                output.seek(0)
        except (OSError,ValueError,Image.DecompressionBombError):
            abort(404)
        return send_file(output,mimetype="image/jpeg",max_age=0)

    @app.post("/assets/upload")
    def asset_upload():
        m = membership(True)
        if not consume_limit("upload", m.organization_id, 60, 3600):
            abort(429)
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
        m = membership(True)
        a = find(m, aid)
        if a.user_id != m.user_id and m.role not in ("owner","admin"):
            abort(403)
        AssetVersion.query.filter_by(asset_id=a.id).delete(synchronize_session=False)
        db.session.delete(a)
        db.session.commit()
        return redirect(url_for("assets_index"), code=303)


    @app.post("/assets/artifact")
    def artifact_save():
        m = membership(True)
        require_full(m)
        if not consume_limit("artifact", m.organization_id, 100, 3600):
            abort(429)
        try:
            language = request.form.get("language", "")
            if language not in ("svg", "html"):
                raise ValueError("Недопустимый формат.")
            title = request.form.get("title", "").strip()
            if not title or len(title)>180 or any(ord(c)<32 or c in "/\\\x7f" for c in title):
                raise ValueError("Введите корректное название.")
            data = request.form.get("code", "").encode("utf-8")
            if len(data)>256*1024:
                raise ValueError("Артефакт должен быть не больше 256 КиБ.")
            name = title if title.lower().endswith("."+language) else title+"."+language
            mime = validate_file(name, data)
            project = linked(Project, request.form.get("project_id",""), m)
            if not project:
                raise ValueError("Выберите проект.")
            brand = linked(Brandbook, str(project.brand_id or ""), m)
            raw = request.form.get("asset_id","")
            if raw:
                if not raw.isascii() or not raw.isdecimal() or len(raw)>10 or int(raw)>2147483647:
                    raise ValueError("Некорректный материал.")
                a = find(m,int(raw))
                if a.project_id!=project.id or a.mime!=mime:
                    raise ValueError("Проект или формат материала не совпадает.")
                if a.user_id!=m.user_id and m.role not in ("owner","admin"):
                    abort(403)
                if AssetVersion.query.filter_by(asset_id=a.id).count()>=100:
                    raise ValueError("Достигнут лимит версий. Создайте новый материал.")
                if not AssetVersion.query.filter_by(asset_id=a.id).first():
                    db.session.add(AssetVersion(asset_id=a.id,user_id=a.user_id,data=a.data))
                a.data=data
                a.size=len(data)
            else:
                a = Asset(organization_id=m.organization_id,user_id=m.user_id,project_id=project.id,
                          brand_id=brand.id if brand else None,name=name,mime=mime,size=len(data),data=data)
                db.session.add(a)
                db.session.flush()
            db.session.add(AssetVersion(asset_id=a.id,user_id=m.user_id,data=data))
            db.session.commit()
            return jsonify(id=a.id,name=a.name,versions_url=url_for("artifact_versions",aid=a.id))
        except ValueError as exc:
            db.session.rollback()
            return jsonify(error=str(exc)),400

    @app.get("/assets/<int:aid>/versions")
    def artifact_versions(aid):
        m = membership()
        require_full(m)
        a = find(m,aid)
        versions = AssetVersion.query.filter_by(asset_id=a.id).order_by(AssetVersion.id.desc()).limit(100).all()
        return jsonify(versions=[{"id":v.id,"created_at":v.created_at.isoformat()+"Z"} for v in versions]),200,{"Cache-Control":"no-store"}

    @app.get("/assets/<int:aid>/versions/<int:vid>")
    def artifact_version(aid,vid):
        m = membership()
        require_full(m)
        a = find(m,aid)
        v = AssetVersion.query.filter_by(id=vid,asset_id=a.id).first_or_404()
        return jsonify(code=v.data.decode("utf-8"),language="svg" if a.mime=="image/svg+xml" else "html"),200,{"Cache-Control":"no-store"}
