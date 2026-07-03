import os
import secrets


def _secret_key():
    return os.getenv("FLASK_SECRET_KEY") or secrets.token_urlsafe(32)


class Config:
    SECRET_KEY = _secret_key()
    INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN", "")
    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_NAME = os.getenv("DB_NAME", "website")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASS = os.getenv("DB_PASS", "")
