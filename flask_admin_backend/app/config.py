import os
import secrets


def _secret_key():
    return os.environ.get("FLASK_SECRET_KEY") or secrets.token_urlsafe(32)


class Config:
    SECRET_KEY = _secret_key()
    INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN", "")
    DB_HOST = os.environ.get("DB_HOST", "db")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASS = os.environ.get("DB_PASS", "")
    ADMIN_DB_NAME = os.environ.get("ADMIN_DB_NAME", "admin")
    SITE_DB_NAME = os.environ.get("SITE_DB_NAME", "website")
    SESSION_COOKIE_NAME = "FLASK_ADMIN_SESSID"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
