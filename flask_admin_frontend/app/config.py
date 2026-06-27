import os
import secrets


def _env_bool(name, default):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _secret_key():
    return os.environ.get("FLASK_SECRET_KEY") or secrets.token_urlsafe(32)


class Config:
    SECRET_KEY = _secret_key()
    BACKEND_URL = os.environ.get("BACKEND_URL", "http://admin_backend:8000")
    INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN", "dev-internal-token-change-me")
    SESSION_COOKIE_NAME = "ADMIN_SESSID"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_IDLE_TIMEOUT_SECONDS = int(os.environ.get("SESSION_IDLE_TIMEOUT_SECONDS", str(30 * 60)))
