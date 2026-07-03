import logging

from flask import (
    Blueprint,
    flash,
    get_flashed_messages,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from .services import auth_service
from .session import (
    begin_pending_mfa,
    clear_pending_mfa,
    current_user,
    end_user_session,
    pending_mfa,
    start_user_session,
)
from ..security_controls import rate_limiter
from ..logs_monitoring.security_event_logger import log_security_event, pseudonymize_identifier

auth_bp = Blueprint("auth", __name__)
MFA_EXPIRED_MESSAGE = "Your verification session has expired. Please sign in again."


def _redirect_expired_mfa():
    clear_pending_mfa()
    flash(MFA_EXPIRED_MESSAGE)
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=("GET", "POST"))
def login():
    if current_user() is not None:
        return redirect(url_for("main.modules"))
    if request.method == "GET" and pending_mfa() is not None:
        return redirect(url_for("auth.verify_otp"))

    error = next(iter(get_flashed_messages()), "")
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
            challenge = auth_service.begin_login(email, password)
            begin_pending_mfa(challenge["account_id"], challenge["challenge_id"])
            rate_limiter.clear(limit_key)
            log_security_event(
                "authn_mfa_challenge_issued",
                outcome="success",
                actor_type="user",
                actor_id=challenge["account_id"],
            )
            return redirect(url_for("auth.verify_otp"))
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


@auth_bp.route("/verify-otp", methods=("GET", "POST"))
def verify_otp():
    if current_user() is not None:
        return redirect(url_for("main.modules"))
    pending = pending_mfa()
    if pending is None:
        return _redirect_expired_mfa()

    error = next(iter(get_flashed_messages()), "")
    if request.method == "POST":
        result = auth_service.verify_login_otp(
            pending["account_id"],
            pending["challenge_id"],
            request.form.get("otp", "").strip(),
        )
        status = result["status"]
        if status == "valid":
            start_user_session(result["account"])
            log_security_event(
                "authn_login_success",
                outcome="success",
                actor_type="user",
                actor_id=result["account"]["user_id"],
            )
            return redirect(url_for("main.modules"))
        if status == "incorrect":
            log_security_event(
                "authn_mfa_failure",
                outcome="failure",
                level=logging.WARNING,
                actor_type="user",
                actor_id=pending["account_id"],
                reason="incorrect_code",
            )
            error = "Incorrect verification code."
        else:
            return _redirect_expired_mfa()

    return render_template("verify_otp.html", error=error, success="")


@auth_bp.route("/resend-otp", methods=("POST",))
def resend_otp():
    pending = pending_mfa()
    if pending is None:
        return _redirect_expired_mfa()

    limit_key = f"discussion-otp-resend:{request.remote_addr}:{pending['account_id']}"
    if rate_limiter.is_limited(limit_key, limit=3, window_seconds=15 * 60):
        return render_template(
            "verify_otp.html",
            error="Too many resend requests. Please try again later.",
            success="",
        ), 429

    rate_limiter.record(limit_key)
    try:
        challenge = auth_service.resend_login_otp(pending["account_id"])
        begin_pending_mfa(challenge["account_id"], challenge["challenge_id"])
        return render_template(
            "verify_otp.html",
            error="",
            success="A new verification code was sent to your registered email address.",
        )
    except ValueError:
        return _redirect_expired_mfa()


@auth_bp.route("/logout", methods=("POST",))
def logout():
    pending = pending_mfa()
    actor_id = session.get("user_id") or (pending["account_id"] if pending else None)
    log_security_event(
        "session_logout",
        outcome="success",
        actor_type="user",
        actor_id=actor_id,
    )
    if pending is not None:
        auth_service.invalidate_login_otp(pending["challenge_id"], pending["account_id"])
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
