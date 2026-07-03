import logging

from flask import Blueprint, redirect, render_template, request, session, url_for

from .services import auth_service
from .session import current_admin, end_admin_session, start_admin_session
from ..security_controls import rate_limiter
from ..logs_monitoring.security_event_logger import log_security_event, pseudonymize_identifier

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
            log_security_event(
                "authn_login_rate_limited",
                outcome="blocked",
                level=logging.WARNING,
                actor_type="administrator",
                subject=pseudonymize_identifier(email),
                reason="too_many_failed_attempts",
            )
            error = "Too many failed login attempts. Please try again later."
            return render_template("login.html", error=error), 429

        try:
            admin = auth_service.authenticate_admin(email, password)
            start_admin_session(admin)
            rate_limiter.clear(limit_key)
            log_security_event(
                "authn_login_success",
                outcome="success",
                actor_type="administrator",
                actor_id=admin.admin_id,
            )
            return redirect(url_for("main.dashboard"))
        except ValueError as exc:
            rate_limiter.record(limit_key)
            log_security_event(
                "authn_login_failure",
                outcome="failure",
                level=logging.WARNING,
                actor_type="administrator",
                subject=pseudonymize_identifier(email),
                reason="invalid_credentials_or_account",
            )
            error = str(exc)

    return render_template("login.html", error=error)


@auth_bp.route("/logout", methods=("POST",))
def logout():
    actor_id = session.get("admin_id")
    log_security_event(
        "session_logout",
        outcome="success",
        actor_type="administrator",
        actor_id=actor_id,
    )
    end_admin_session()
    return redirect(url_for("auth.login"))
