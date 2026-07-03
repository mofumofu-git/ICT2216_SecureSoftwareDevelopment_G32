import logging

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

from .services import auth_service
from .session import current_user, end_user_session, start_user_session
from ..security_controls import rate_limiter
from ..logs_monitoring.security_event_logger import log_security_event, pseudonymize_identifier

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
            log_security_event(
                "authn_login_rate_limited",
                outcome="blocked",
                level=logging.WARNING,
                actor_type="user",
                subject=pseudonymize_identifier(email),
                reason="too_many_failed_attempts",
            )
            error = "Too many failed login attempts. Please try again later."
            return render_template("login.html", error=error), 429

        try:
            user = auth_service.authenticate_user(email, password)
            start_user_session(user)
            rate_limiter.clear(limit_key)
            log_security_event(
                "authn_login_success",
                outcome="success",
                actor_type="user",
                actor_id=user["user_id"],
            )
            return redirect(url_for("main.modules"))
        except ValueError as exc:
            rate_limiter.record(limit_key)
            log_security_event(
                "authn_login_failure",
                outcome="failure",
                level=logging.WARNING,
                actor_type="user",
                subject=pseudonymize_identifier(email),
                reason="invalid_credentials_or_account",
            )
            error = str(exc)

    return render_template("login.html", error=error)


@auth_bp.route("/logout", methods=("POST",))
def logout():
    actor_id = session.get("user_id")
    log_security_event(
        "session_logout",
        outcome="success",
        actor_type="user",
        actor_id=actor_id,
    )
    end_user_session()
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
            log_security_event(
                "password_reset_request_rate_limited",
                outcome="blocked",
                level=logging.WARNING,
                subject=pseudonymize_identifier(email),
                reason="too_many_requests",
            )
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
    seconds_remaining = 0
    link_valid = False
    if request.method == "POST":
        limit_key = f"discussion-reset-submit:{request.remote_addr}:{token}"
        if rate_limiter.is_limited(limit_key, limit=5, window_seconds=60 * 60):
            log_security_event(
                "password_reset_rate_limited",
                outcome="blocked",
                level=logging.WARNING,
                reason="too_many_attempts",
            )
            error = "Too many reset attempts. Please request a new reset link later."
            return render_template(
                "reset_password.html",
                error=error,
                success=success,
                token=token,
                seconds_remaining=seconds_remaining,
                link_valid=link_valid,
            ), 429
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        try:
            auth_service.reset_password(token, password, confirm_password)
            rate_limiter.clear(limit_key)
            log_security_event(
                "password_reset_success",
                outcome="success",
            )
            success = "Password reset. You can now log in."
        except ValueError as exc:
            rate_limiter.record(limit_key)
            log_security_event(
                "password_reset_failure",
                outcome="failure",
                level=logging.WARNING,
                reason="invalid_expired_or_policy_failure",
            )
            error = str(exc)

    if not success:
        try:
            status = auth_service.get_password_reset_status(token)
            seconds_remaining = status["seconds_remaining"]
            link_valid = True
        except ValueError as exc:
            error = str(exc)

    return render_template(
        "reset_password.html",
        error=error,
        success=success,
        token=token,
        seconds_remaining=seconds_remaining,
        link_valid=link_valid,
    )
