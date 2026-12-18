from io import BytesIO
from flask import request, session, abort, redirect, flash, send_file
from PIL import Image, ImageOps, UnidentifiedImageError
from extensions import db
from models import User, Membership
from services.security import current_membership, consume_limit, client_identity

def register_account(app):
    def current():
        membership = current_membership()
        if not membership:
            abort(403)
        return db.session.get(User, membership.user_id)

    @app.post("/account/profile")
    def profile():
        user = current()
        name = request.form.get("name", "").strip()
        bio = request.form.get("bio", "").strip()
        if not 1 <= len(name) <= 120 or len(bio) > 500:
            abort(400)
        user.name, user.bio = name, bio
        db.session.commit()
        flash("Профиль сохранён.")
        return redirect("/#settings")

    @app.post("/account/avatar")
    def avatar_upload():
        user = current()
        def failed(message):
            flash(message, "avatar_error")
            return redirect("/#settings", code=303)
        file = request.files.get("avatar")
        if not file or not file.filename:
            return failed("Выберите изображение.")
        try:
            raw = file.read(5*1024*1024+1)
            if len(raw)>5*1024*1024:
                return failed("Размер фотографии превышает 5 МБ.")
            with Image.open(BytesIO(raw)) as im:
                if im.format not in ("JPEG","PNG","WEBP"):
                    return failed("Поддерживаются JPEG, PNG и WebP. Для HEIC экспортируйте фото в JPEG.")
                if im.width*im.height > 40000000:
                    return failed("Разрешение фотографии слишком большое (максимум 40 Мп).")
                im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGB"), (256,256))
                out = BytesIO()
                im.save(out, format="JPEG", quality=88)
                user.avatar = out.getvalue()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
            return failed("Не удалось прочитать изображение. Попробуйте экспортировать его в JPEG или PNG.")
        db.session.commit()
        flash("Фото профиля обновлено.")
        return redirect("/#settings")

    @app.get("/account/avatar")
    def avatar_read():
        user = current()
        if not user.avatar:
            abort(404)
        return send_file(BytesIO(user.avatar), mimetype="image/jpeg", max_age=0), 200, {"Cache-Control":"private, no-store"}

    @app.post("/account/avatar/delete")
    def avatar_delete():
        user = current()
        user.avatar = None
        db.session.commit()
        return redirect("/#settings")

    @app.post("/account/theme")
    def theme():
        user = current()
        value = request.form.get("theme")
        if value not in ("light","dark","system"):
            abort(400)
        user.theme = value
        db.session.commit()
        return redirect("/#settings")

    @app.post("/account/password")
    def password():
        user = current()
        if not consume_limit("password", user.id, 10, 300):
            abort(429)
        old = request.form.get("old","")
        new = request.form.get("new","")
        if len(old)>256 or not 12<=len(new)<=256 or not user.verify(old):
            flash("Проверьте текущий пароль и длину нового пароля.")
            return redirect("/#security")
        user.set_password(new)
        user.auth_version += 1
        db.session.commit()
        session.clear()
        return redirect("/login")
