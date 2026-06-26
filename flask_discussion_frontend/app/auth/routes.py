import time

from flask import Blueprint, redirect, render_template, request, session, url_for

from .services import auth_service
from .session import current_user
from ..security_controls import LAST_ACTIVITY_KEY, rate_limiter

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if current_user() is not None:
        return redirect(url_for("main.modules"))

    error = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        limit_key = f"discussion-login:{request.remote_addr}:{email.lower()}"
        if rate_limiter.is_limited(limit_key, limit=5, window_seconds=15 * 60):
            error = "Too many failed login attempts. Please try again later."
            return render_template("login.html", error=error), 429

        try:
            user = auth_service.authenticate_user(email, password)
            session.clear()
            session.permanent = True
            session["user_id"] = int(user["user_id"])
            session["email"] = user["user_email"]
            session["display_name"] = user["user_name"]
            session["initial"] = user["user_name"].strip()[:1].upper() or "U"
            session["is_moderator"] = int(user["is_moderator"]) == 1
            session["role"] = "moderator" if session["is_moderator"] else "student"
            session["points_count"] = int(user["points_count"])
            session[LAST_ACTIVITY_KEY] = int(time.time())
            rate_limiter.clear(limit_key)
            return redirect(url_for("main.modules"))
        except ValueError as exc:
            rate_limiter.record(limit_key)
            error = str(exc)

    return render_template("login.html", error=error)


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=("GET", "POST"))
def forgot_password():
    if current_user() is not None:
        return redirect(url_for("main.modules"))

    error = ""
    success = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        limit_key = f"discussion-reset-request:{request.remote_addr}:{email.lower()}"
        if rate_limiter.is_limited(limit_key, limit=3, window_seconds=60 * 60):
            error = "Too many password reset requests. Please try again later."
            return render_template("forgot_password.html", error=error, success=success), 429
        if not email:
            error = "Please enter your email."
        else:
            rate_limiter.record(limit_key)
            try:
                auth_service.create_password_reset(email, request.host_url)
                success = "If that email is registered, a reset link has been sent."
            except ValueError as exc:
                error = str(exc)

    return render_template("forgot_password.html", error=error, success=success)


@auth_bp.route("/reset-password/<token>", methods=("GET", "POST"))
def reset_password(token):
    if current_user() is not None:
        return redirect(url_for("main.modules"))

    error = ""
    success = ""
    if request.method == "POST":
        limit_key = f"discussion-reset-submit:{request.remote_addr}:{token}"
        if rate_limiter.is_limited(limit_key, limit=5, window_seconds=60 * 60):
            error = "Too many reset attempts. Please request a new reset link later."
            return render_template("reset_password.html", error=error, success=success, token=token), 429
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        try:
            auth_service.reset_password(token, password, confirm_password)
            rate_limiter.clear(limit_key)
            success = "Password reset. You can now log in."
        except ValueError as exc:
            rate_limiter.record(limit_key)
            error = str(exc)

    return render_template("reset_password.html", error=error, success=success, token=token)
