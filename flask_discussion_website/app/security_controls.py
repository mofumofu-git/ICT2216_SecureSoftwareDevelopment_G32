import secrets
import time
from collections import defaultdict, deque
from datetime import timedelta
from html import escape

from flask import abort, redirect, render_template, request, session, url_for
from markupsafe import Markup


CSRF_SESSION_KEY = "csrf_token"
LAST_ACTIVITY_KEY = "_last_activity"
SESSION_TIMEOUT_SECONDS = 30 * 60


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
        abort(400)


def register_security_controls(app, login_endpoint, session_key):
    app.permanent_session_lifetime = timedelta(seconds=SESSION_TIMEOUT_SECONDS)

    @app.before_request
    def enforce_security_controls():
        if request.endpoint == "static":
            return None

        if request.method == "POST":
            verify_csrf_token()

        if session.get(session_key):
            now = int(time.time())
            last_activity = int(session.get(LAST_ACTIVITY_KEY, now))
            if now - last_activity > SESSION_TIMEOUT_SECONDS:
                session.clear()
                return redirect(url_for(login_endpoint))
            session.permanent = True
            session[LAST_ACTIVITY_KEY] = now

        return None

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
        return render_template("error.html", status_code=500, title="Something went wrong"), 500
