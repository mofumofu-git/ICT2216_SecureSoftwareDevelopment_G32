import os


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "admin-dev-change-me")
    INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN", "dev-internal-token-change-me")
    DB_HOST = os.environ.get("DB_HOST", "db")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASS = os.environ.get("DB_PASS", "")
    ADMIN_DB_NAME = os.environ.get("ADMIN_DB_NAME", "admin")
    SITE_DB_NAME = os.environ.get("SITE_DB_NAME", "website")
    SESSION_COOKIE_NAME = "FLASK_ADMIN_SESSID"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
