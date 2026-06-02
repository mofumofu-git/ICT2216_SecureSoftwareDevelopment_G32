from flask import Blueprint, redirect, render_template, request, session, url_for

from .services import create_user, get_user_by_email
from .session import current_user

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if current_user() is not None:
        return redirect(url_for("main.modules"))

    error = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not email or not password:
            error = "Please enter your email and password."
        else:
            user = get_user_by_email(email)

            if user is None or user["user_password"] != password:
                error = "Invalid email or password."
            else:
                session.clear()
                session["user_id"] = int(user["user_id"])
                session["email"] = user["user_email"]
                session["display_name"] = user["user_name"]
                session["initial"] = user["user_name"].strip()[:1].upper() or "U"
                session["is_moderator"] = int(user["is_moderator"]) == 1
                session["role"] = "moderator" if session["is_moderator"] else "student"
                session["points_count"] = int(user["points_count"])
                return redirect(url_for("main.modules"))

    return render_template("login.html", error=error)


@auth_bp.route("/register", methods=("GET", "POST"))
def register():
    if current_user() is not None:
        return redirect(url_for("main.modules"))

    error = ""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        enrolled_program = request.form.get("enrolled_program", "").strip() or "PROGRAM_PLACEHOLDER"
        cohort = request.form.get("cohort", "").strip() or "COHORT_PLACEHOLDER"

        if not name or not email or not password or not confirm_password:
            error = "Please complete all required fields."
        elif len(name) > 64:
            error = "Name must be 64 characters or fewer."
        elif len(email) > 40:
            error = "Email must be 40 characters or fewer."
        elif len(password) > 64:
            error = "Password must be 64 characters or fewer."
        elif password != confirm_password:
            error = "Passwords do not match."
        elif len(enrolled_program) > 64:
            error = "Program must be 64 characters or fewer."
        elif len(cohort) > 32:
            error = "Cohort must be 32 characters or fewer."
        elif get_user_by_email(email) is not None:
            error = "An account with that email already exists."
        else:
            user_id = create_user(email, password, name, enrolled_program, cohort)
            session.clear()
            session["user_id"] = int(user_id)
            session["email"] = email
            session["display_name"] = name
            session["initial"] = name[:1].upper() or "U"
            session["is_moderator"] = False
            session["role"] = "student"
            session["points_count"] = 0
            return redirect(url_for("main.modules"))

    return render_template("register.html", error=error)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
