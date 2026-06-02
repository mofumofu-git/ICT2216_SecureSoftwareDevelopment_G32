from flask import Blueprint, redirect, render_template, request, session, url_for

from .services import get_admin_by_email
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

        if not email or not password:
            error = "Please enter your email and password."
        else:
            admin = get_admin_by_email(email)
            if admin is None or admin["admin_password"] != password:
                error = "Invalid email or password."
            else:
                session.clear()
                session["admin_id"] = int(admin["admin_id"])
                session["admin_email"] = admin["admin_email"]
                session["admin_name"] = admin["admin_name"]
                return redirect(url_for("main.dashboard"))

    return render_template("login.html", error=error)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
