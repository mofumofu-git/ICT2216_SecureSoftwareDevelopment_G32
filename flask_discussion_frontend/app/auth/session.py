import hashlib
import secrets
import time
from functools import wraps

from flask import g, redirect, request, session, url_for

from ..backend_client import RemoteService


ROLE_STUDENT = "student"
ROLE_MODERATOR = "moderator"

SESSION_NONCE_KEY = "_session_nonce"
SESSION_ISSUED_AT_KEY = "_session_issued_at"
SESSION_LAST_ACTIVITY_KEY = "_last_activity"
SESSION_FINGERPRINT_KEY = "_session_fingerprint"
PENDING_ACCOUNT_KEY = "_pending_mfa_account_id"
PENDING_CHALLENGE_KEY = "_pending_mfa_challenge_id"

AUTH_SESSION_KEYS = {
    "user_id",
    "email",
    "display_name",
    "initial",
    "role",
    "is_moderator",
    "points_count",
    SESSION_NONCE_KEY,
    SESSION_ISSUED_AT_KEY,
    SESSION_LAST_ACTIVITY_KEY,
    SESSION_FINGERPRINT_KEY,
}

user_repository = RemoteService("user_repository")


class ActiveSessionRegistry:
    def __init__(self):
        self._nonces_by_user_id = {}

    def issue(self, user_id, nonce):
        self._nonces_by_user_id[int(user_id)] = nonce

    def is_current(self, user_id, nonce):
        active_nonce = self._nonces_by_user_id.get(int(user_id))
        return bool(active_nonce and nonce and secrets.compare_digest(active_nonce, nonce))

    def revoke(self, user_id, nonce=None):
        try:
            normalized_user_id = int(user_id)
        except (TypeError, ValueError):
            return

        active_nonce = self._nonces_by_user_id.get(normalized_user_id)
        if nonce is None or (active_nonce and secrets.compare_digest(active_nonce, nonce)):
            self._nonces_by_user_id.pop(normalized_user_id, None)

    def clear(self):
        self._nonces_by_user_id.clear()


active_session_registry = ActiveSessionRegistry()


def begin_pending_mfa(account_id, challenge_id):
    session.clear()
    session[PENDING_ACCOUNT_KEY] = int(account_id)
    session[PENDING_CHALLENGE_KEY] = str(challenge_id)


def pending_mfa():
    account_id = _session_int(PENDING_ACCOUNT_KEY)
    challenge_id = session.get(PENDING_CHALLENGE_KEY)
    if account_id is None or not isinstance(challenge_id, str) or not challenge_id:
        clear_pending_mfa()
        return None
    return {"account_id": account_id, "challenge_id": challenge_id}


def clear_pending_mfa():
    session.pop(PENDING_ACCOUNT_KEY, None)
    session.pop(PENDING_CHALLENGE_KEY, None)


def start_user_session(user):
    user_id = int(user["user_id"])
    is_moderator = int(user.get("is_moderator", 0)) == 1
    now = int(time.time())
    nonce = secrets.token_urlsafe(32)

    session.clear()
    session.permanent = True
    session["user_id"] = user_id
    session["email"] = user["user_email"]
    session["display_name"] = user["user_name"]
    session["initial"] = user["user_name"].strip()[:1].upper() or "U"
    session["is_moderator"] = is_moderator
    session["role"] = ROLE_MODERATOR if is_moderator else ROLE_STUDENT
    session["points_count"] = int(user["points_count"])
    session[SESSION_NONCE_KEY] = nonce
    session[SESSION_ISSUED_AT_KEY] = now
    session[SESSION_LAST_ACTIVITY_KEY] = now
    session[SESSION_FINGERPRINT_KEY] = request_fingerprint()

    active_session_registry.issue(user_id, nonce)


def end_user_session():
    _clear_authenticated_session()


def current_user():
    if getattr(g, "auth_session_status", None) in {"invalid", "expired"}:
        return None

    user_id = _session_int("user_id")
    if user_id is None:
        return None

    latest = user_repository.find_session_status_by_id(user_id)
    if latest is None or latest["account_status"] != "active":
        return None

    is_moderator = bool(latest.get("is_moderator", session.get("is_moderator", False)))
    role = ROLE_MODERATOR if is_moderator else ROLE_STUDENT
    session["is_moderator"] = is_moderator
    session["role"] = role
    session["points_count"] = int(latest["points_count"])

    return {
        "id": user_id,
        "email": session.get("email", ""),
        "display_name": session.get("display_name", "User"),
        "initial": session.get("initial", "U"),
        "role": role,
        "is_moderator": is_moderator,
        "points_count": int(latest["points_count"]),
    }


def validate_authenticated_session(idle_timeout_seconds):
    if not _has_auth_session():
        return "anonymous"

    user_id = _session_int("user_id")
    nonce = session.get(SESSION_NONCE_KEY)
    issued_at = _session_int(SESSION_ISSUED_AT_KEY)
    last_activity = _session_int(SESSION_LAST_ACTIVITY_KEY)
    fingerprint = session.get(SESSION_FINGERPRINT_KEY)

    if (
        user_id is None
        or not isinstance(nonce, str)
        or not nonce
        or issued_at is None
        or last_activity is None
        or not isinstance(fingerprint, str)
        or not fingerprint
    ):
        return "invalid"

    if not active_session_registry.is_current(user_id, nonce):
        return "invalid"

    if not secrets.compare_digest(fingerprint, request_fingerprint()):
        return "invalid"

    now = int(time.time())
    if now - last_activity > int(idle_timeout_seconds):
        return "expired"

    latest = user_repository.find_session_status_by_id(user_id)
    if latest is None or latest["account_status"] != "active":
        return "invalid"

    session.permanent = True
    session[SESSION_LAST_ACTIVITY_KEY] = now
    return "valid"


def request_fingerprint():
    remote_addr = request.remote_addr or ""
    user_agent = request.headers.get("User-Agent", "")
    return hashlib.sha256(f"{remote_addr}\0{user_agent}".encode("utf-8")).hexdigest()


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped_view


def _has_auth_session():
    return any(key in session for key in AUTH_SESSION_KEYS)


def _session_int(key):
    try:
        return int(session.get(key))
    except (TypeError, ValueError):
        return None


def _clear_authenticated_session():
    user_id = _session_int("user_id")
    nonce = session.get(SESSION_NONCE_KEY)
    active_session_registry.revoke(user_id, nonce if isinstance(nonce, str) else None)
    session.clear()
