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
    DB_HOST = os.environ.get("DB_HOST", "db")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASS = os.environ.get("DB_PASS", "")
    ADMIN_DB_NAME = os.environ.get("ADMIN_DB_NAME", "admin")
    SITE_DB_NAME = os.environ.get("SITE_DB_NAME", "website")
    SESSION_COOKIE_NAME = "ADMIN_SESSID"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_IDLE_TIMEOUT_SECONDS = int(os.environ.get("SESSION_IDLE_TIMEOUT_SECONDS", str(30 * 60)))
