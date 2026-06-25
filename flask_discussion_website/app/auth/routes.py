from flask import Blueprint, current_app, redirect, render_template, request, url_for

from .services import auth_service
from .session import current_user, end_user_session, start_user_session
from ..security_controls import rate_limiter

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
            start_user_session(user)
            rate_limiter.clear(limit_key)
            return redirect(url_for("main.modules"))
        except ValueError as exc:
            rate_limiter.record(limit_key)
            error = str(exc)

    return render_template("login.html", error=error)


@auth_bp.route("/logout", methods=("POST",))
def logout():
    end_user_session()
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=("GET", "POST"))
def forgot_password():
    if current_user() is not None:
        return redirect(url_for("main.modules"))

    error = ""
    success = ""
    reset_url = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        limit_key = f"discussion-reset-request:{request.remote_addr}:{email.lower()}"
        if rate_limiter.is_limited(limit_key, limit=3, window_seconds=60 * 60):
            error = "Too many password reset requests. Please try again later."
            return render_template("forgot_password.html", error=error, success=success, reset_url=reset_url), 429
        if not email:
            error = "Please enter your email."
        else:
            rate_limiter.record(limit_key)
            generated_reset_url = auth_service.create_password_reset(email, request.host_url)
            if current_app.config.get("SHOW_PASSWORD_RESET_LINKS"):
                reset_url = generated_reset_url or ""
            success = "If that email is registered, a reset link has been sent."

    return render_template("forgot_password.html", error=error, success=success, reset_url=reset_url)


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
