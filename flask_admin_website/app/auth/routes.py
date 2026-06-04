from flask import Blueprint, redirect, render_template, request, session, url_for

from .services import authenticate_admin
from .session import current_admin

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if current_admin() is not None:
        return redirect(url_for("main.dashboard"))

    error = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        try:
            admin = authenticate_admin(email, password)
            session.clear()
            session["admin_id"] = int(admin.admin_id)
            session["admin_email"] = admin.admin_email
            session["admin_name"] = admin.admin_name
            return redirect(url_for("main.dashboard"))
        except ValueError as exc:
            error = str(exc)

    return render_template("login.html", error=error)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
