from functools import wraps

from flask import redirect, session, url_for

from ..backend_client import RemoteService


user_repository = RemoteService("user_repository")


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None

    latest = user_repository.find_session_status_by_id(user_id)
    if latest is None or latest["account_status"] != "active":
        session.clear()
        return None

    return {
        "id": user_id,
        "email": session.get("email", ""),
        "display_name": session.get("display_name", "User"),
        "initial": session.get("initial", "U"),
        "role": session.get("role", "student"),
        "is_moderator": bool(session.get("is_moderator", False)),
        "points_count": int(latest["points_count"]) if latest else int(session.get("points_count", 0)),
    }


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped_view
