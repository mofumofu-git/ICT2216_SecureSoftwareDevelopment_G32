import os


def _env_bool(name, default):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY")
    BACKEND_URL = os.environ.get("BACKEND_URL", "http://admin_backend:8000")
    INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN")
    PREFERRED_URL_SCHEME = "https"
    SESSION_COOKIE_NAME = "ADMIN_SESSID"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_IDLE_TIMEOUT_SECONDS = int(os.environ.get("SESSION_IDLE_TIMEOUT_SECONDS", str(30 * 60)))
    FORCE_HTTPS = _env_bool("FORCE_HTTPS", True)
    TRUST_PROXY_HEADERS = _env_bool("TRUST_PROXY_HEADERS", False)
    HSTS_MAX_AGE_SECONDS = int(os.environ.get("HSTS_MAX_AGE_SECONDS", str(365 * 24 * 60 * 60)))
    HSTS_INCLUDE_SUBDOMAINS = _env_bool("HSTS_INCLUDE_SUBDOMAINS", False)
