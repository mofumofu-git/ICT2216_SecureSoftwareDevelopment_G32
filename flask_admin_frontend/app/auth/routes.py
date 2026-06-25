from flask import Blueprint, redirect, render_template, request, session, url_for

from .services import auth_service
from .session import current_admin
from ..security_controls import LAST_ACTIVITY_KEY, rate_limiter
import time

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if current_admin() is not None:
        return redirect(url_for("main.dashboard"))

    error = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        limit_key = f"admin-login:{request.remote_addr}:{email.lower()}"
        if rate_limiter.is_limited(limit_key, limit=5, window_seconds=15 * 60):
            error = "Too many failed login attempts. Please try again later."
            return render_template("login.html", error=error), 429

        try:
            admin = auth_service.authenticate_admin(email, password)
            session.clear()
            session.permanent = True
            session["admin_id"] = int(admin.admin_id)
            session["admin_email"] = admin.admin_email
            session["admin_name"] = admin.admin_name
            session[LAST_ACTIVITY_KEY] = int(time.time())
            rate_limiter.clear(limit_key)
            return redirect(url_for("main.dashboard"))
        except ValueError as exc:
            rate_limiter.record(limit_key)
            error = str(exc)

    return render_template("login.html", error=error)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
