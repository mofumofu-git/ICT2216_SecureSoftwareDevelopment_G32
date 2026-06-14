from functools import wraps

from flask import redirect, session, url_for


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
