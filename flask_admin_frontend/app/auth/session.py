import hashlib
import secrets
import time
from functools import wraps

from flask import abort, g, redirect, request, session, url_for

from ..backend_client import RemoteService


ROLE_ADMINISTRATOR = "administrator"

SESSION_NONCE_KEY = "_session_nonce"
SESSION_ISSUED_AT_KEY = "_session_issued_at"
SESSION_LAST_ACTIVITY_KEY = "_last_activity"
SESSION_FINGERPRINT_KEY = "_session_fingerprint"
PENDING_ACCOUNT_KEY = "_pending_mfa_account_id"
PENDING_CHALLENGE_KEY = "_pending_mfa_challenge_id"

AUTH_SESSION_KEYS = {
    "admin_id",
    "admin_email",
    "admin_name",
    "role",
    SESSION_NONCE_KEY,
    SESSION_ISSUED_AT_KEY,
    SESSION_LAST_ACTIVITY_KEY,
    SESSION_FINGERPRINT_KEY,
}

admin_repository = RemoteService("admin_repository")


class ActiveSessionRegistry:
    def __init__(self):
        self._nonces_by_admin_id = {}

    def issue(self, admin_id, nonce):
        self._nonces_by_admin_id[int(admin_id)] = nonce

    def is_current(self, admin_id, nonce):
        active_nonce = self._nonces_by_admin_id.get(int(admin_id))
        return bool(active_nonce and nonce and secrets.compare_digest(active_nonce, nonce))

    def revoke(self, admin_id, nonce=None):
        try:
            normalized_admin_id = int(admin_id)
        except (TypeError, ValueError):
            return

        active_nonce = self._nonces_by_admin_id.get(normalized_admin_id)
        if nonce is None or (active_nonce and secrets.compare_digest(active_nonce, nonce)):
            self._nonces_by_admin_id.pop(normalized_admin_id, None)

    def clear(self):
        self._nonces_by_admin_id.clear()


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


def start_admin_session(admin):
    admin_id = int(admin.admin_id)
    now = int(time.time())
    nonce = secrets.token_urlsafe(32)

    session.clear()
    session.permanent = True
    session["admin_id"] = admin_id
    session["admin_email"] = admin.admin_email
    session["admin_name"] = admin.admin_name
    session["role"] = ROLE_ADMINISTRATOR
    session[SESSION_NONCE_KEY] = nonce
    session[SESSION_ISSUED_AT_KEY] = now
    session[SESSION_LAST_ACTIVITY_KEY] = now
    session[SESSION_FINGERPRINT_KEY] = request_fingerprint()

    active_session_registry.issue(admin_id, nonce)


def end_admin_session():
    _clear_authenticated_session()


def current_admin():
    if getattr(g, "auth_session_status", None) in {"invalid", "expired"}:
        return None

    admin_id = _session_int("admin_id")
    if admin_id is None:
        return None

    admin = admin_repository.find_by_id(admin_id)
    if admin is None:
        return None

    session["admin_email"] = admin.admin_email
    session["admin_name"] = admin.admin_name
    session["role"] = ROLE_ADMINISTRATOR

    return {
        "id": admin_id,
        "email": admin.admin_email,
        "name": admin.admin_name,
        "role": ROLE_ADMINISTRATOR,
    }


def validate_authenticated_session(idle_timeout_seconds):
    if not _has_auth_session():
        return "anonymous"

    admin_id = _session_int("admin_id")
    nonce = session.get(SESSION_NONCE_KEY)
    issued_at = _session_int(SESSION_ISSUED_AT_KEY)
    last_activity = _session_int(SESSION_LAST_ACTIVITY_KEY)
    fingerprint = session.get(SESSION_FINGERPRINT_KEY)

    if (
        admin_id is None
        or not isinstance(nonce, str)
        or not nonce
        or issued_at is None
        or last_activity is None
        or not isinstance(fingerprint, str)
        or not fingerprint
    ):
        return "invalid"

    if not active_session_registry.is_current(admin_id, nonce):
        return "invalid"

    if not secrets.compare_digest(fingerprint, request_fingerprint()):
        return "invalid"

    now = int(time.time())
    if now - last_activity > int(idle_timeout_seconds):
        return "expired"

    if admin_repository.find_by_id(admin_id) is None:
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
        if current_admin() is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped_view


def administrator_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        admin = current_admin()
        if admin is None:
            return redirect(url_for("auth.login"))
        if admin.get("role") != ROLE_ADMINISTRATOR:
            abort(403)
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
    admin_id = _session_int("admin_id")
    nonce = session.get(SESSION_NONCE_KEY)
    active_session_registry.revoke(admin_id, nonce if isinstance(nonce, str) else None)
    session.clear()
