import logging
import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta
from html import escape

from flask import abort, redirect, render_template, request, session, url_for
from markupsafe import Markup

from .auth.session import SESSION_LAST_ACTIVITY_KEY, validate_authenticated_session
from .logs_monitoring.security_event_logger import log_security_event


CSRF_SESSION_KEY = "csrf_token"
LAST_ACTIVITY_KEY = SESSION_LAST_ACTIVITY_KEY
SESSION_TIMEOUT_SECONDS = 30 * 60
CSP_POLICY = (
    "default-src 'self'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'; "
    "object-src 'none'; "
    "script-src 'self'; "
    "script-src-attr 'none'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'"
)


class InMemoryRateLimiter:
    def __init__(self):
        self._attempts = defaultdict(deque)

    def is_limited(self, key, limit, window_seconds):
        now = time.time()
        attempts = self._attempts[key]
        while attempts and attempts[0] <= now - window_seconds:
            attempts.popleft()
        return len(attempts) >= limit

    def record(self, key):
        self._attempts[key].append(time.time())

    def clear(self, key):
        self._attempts.pop(key, None)


rate_limiter = InMemoryRateLimiter()


def get_csrf_token():
    if CSRF_SESSION_KEY not in session:
        session[CSRF_SESSION_KEY] = secrets.token_urlsafe(32)
    return session[CSRF_SESSION_KEY]


def csrf_field():
    token = escape(get_csrf_token())
    return Markup(f'<input type="hidden" name="csrf_token" value="{token}">')


def verify_csrf_token():
    submitted = request.form.get("csrf_token", "")
    if not secrets.compare_digest(get_csrf_token(), submitted):
        log_security_event(
            "csrf_validation_failed",
            outcome="failure",
            level=logging.WARNING,
            reason="missing_or_invalid_token",
        )
        abort(400)


def register_security_controls(app, login_endpoint, session_key):
    idle_timeout_seconds = int(app.config.get("SESSION_IDLE_TIMEOUT_SECONDS", SESSION_TIMEOUT_SECONDS))
    app.permanent_session_lifetime = timedelta(seconds=idle_timeout_seconds)

    @app.before_request
    def enforce_security_controls():
        if request.endpoint == "static":
            return None

        actor_id = session.get(session_key)
        session_status = validate_authenticated_session(idle_timeout_seconds)
        if session_status in {"invalid", "expired"} and request.endpoint != login_endpoint:
            log_security_event(
                "session_validation_failed",
                outcome="failure",
                level=logging.WARNING,
                actor_type="administrator",
                actor_id=actor_id,
                reason=session_status,
            )
            return redirect(url_for(login_endpoint))

        if request.method == "POST":
            verify_csrf_token()

        return None

    @app.after_request
    def add_security_headers(response):
        response.headers["Content-Security-Policy"] = CSP_POLICY
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    @app.context_processor
    def inject_security_helpers():
        return {
            "csrf_token": get_csrf_token,
            "csrf_field": csrf_field,
        }

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("error.html", status_code=400, title="Bad request"), 400

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("error.html", status_code=403, title="Access denied"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("error.html", status_code=404, title="Page not found"), 404

    @app.errorhandler(500)
    def server_error(error):
        log_security_event(
            "application_error",
            outcome="error",
            level=logging.ERROR,
            reason="unhandled_frontend_exception",
        )
        return render_template("error.html", status_code=500, title="Something went wrong"), 500
