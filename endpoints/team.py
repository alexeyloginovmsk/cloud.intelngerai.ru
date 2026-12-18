"""Team management; all operations are scoped to the current organization."""
from datetime import datetime
from flask import abort, flash, redirect, render_template, request, current_app
from extensions import db
from models import Invitation, Membership, Organization, User
from services.security import current_membership

def register_team(app):
    def context(admin=False):
        m = current_membership()
        if not m or (admin and m.role not in ("owner","admin")):
            abort(403)
        return m

    @app.get("/team")
    def team_index():
        m = current_membership()
        if not m:
            return redirect("/login")
        members = db.session.query(Membership, User).join(User, User.id==Membership.user_id).filter(
            Membership.organization_id==m.organization_id).order_by(User.name).all()
        invitations = []
        if m.role in ("owner","admin"):
            invitations = Invitation.query.filter_by(organization_id=m.organization_id, used=False).filter(
                Invitation.expires_at > datetime.utcnow()).order_by(Invitation.id.desc()).all()
        return render_template("workspace.html", section="team", user=db.session.get(User,m.user_id),
            org=db.session.get(Organization,m.organization_id), membership=m, team_members=members,
            invitations=invitations)

    @app.post("/team/members/<int:uid>/role")
    def team_role(uid):
        m = context(True)
        target = db.session.get(Membership,(uid,m.organization_id))
        if not target:
            abort(404)
        role = request.form.get("role")
        if target.user_id==m.user_id or target.role=="owner" or role not in ("admin","designer","member"):
            abort(403)
        if m.role!="owner" and (target.role=="admin" or role=="admin"):
            abort(403)
        target.role=role
        db.session.commit()
        current_app.logger.info("Team role actor=%s org=%s member=%s role=%s", m.user_id,m.organization_id,uid,role)
        flash("Роль обновлена.")
        return redirect("/team",code=303)

    @app.post("/team/members/<int:uid>/remove")
    def team_remove(uid):
        m = context(True)
        target = db.session.get(Membership,(uid,m.organization_id))
        if not target:
            abort(404)
        if uid==m.user_id or target.role=="owner" or (m.role!="owner" and target.role=="admin"):
            abort(403)
        db.session.delete(target)
        db.session.commit()
        current_app.logger.info("Team access revoked actor=%s org=%s member=%s", m.user_id,m.organization_id,uid)
        flash("Доступ участника отозван.")
        return redirect("/team",code=303)

    @app.post("/team/invitations/<int:iid>/revoke")
    def team_revoke(iid):
        m = context(True)
        item = Invitation.query.filter_by(id=iid,organization_id=m.organization_id).first_or_404()
        if m.role!="owner" and item.role=="admin":
            abort(403)
        item.expires_at=datetime.utcnow()
        db.session.commit()
        current_app.logger.info("Invitation revoked actor=%s org=%s invitation=%s", m.user_id,m.organization_id,iid)
        flash("Приглашение отозвано.")
        return redirect("/team",code=303)

    @app.post("/team/edition")
    def team_edition():
        m=context(True)
        if m.role!="owner":
            abort(403)
        edition=request.form.get("edition")
        if edition not in ("lite","full"):
            abort(400)
        db.session.get(Organization,m.organization_id).edition=edition
        db.session.commit()
        current_app.logger.info("Edition changed actor=%s org=%s edition=%s", m.user_id,m.organization_id,edition)
        flash("Версия рабочего пространства обновлена. Материалы и проекты сохранены.")
        return redirect("/team",code=303)
