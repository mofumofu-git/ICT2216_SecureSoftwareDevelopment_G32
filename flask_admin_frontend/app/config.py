import os


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "admin-dev-change-me")
    BACKEND_URL = os.environ.get("BACKEND_URL", "http://admin_backend:8000")
    INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN", "dev-internal-token-change-me")
    SESSION_COOKIE_NAME = "FLASK_ADMIN_SESSID"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
