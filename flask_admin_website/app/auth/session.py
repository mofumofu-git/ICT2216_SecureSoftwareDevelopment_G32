from functools import wraps
import secrets

from flask import abort, redirect, request, session, url_for


def current_admin():
    admin_id = session.get("admin_id")
    if not admin_id:
        return None
    return {
        "id": int(admin_id),
        "email": session.get("admin_email", ""),
        "name": session.get("admin_name", ""),
    }


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if current_admin() is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped_view


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def verify_csrf():
    submitted = request.form.get("csrf_token", "")
    if not secrets.compare_digest(csrf_token(), submitted):
        abort(403)
