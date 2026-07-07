import os


def _env_bool(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY")
    BACKEND_URL = os.getenv("BACKEND_URL", "http://discussion_backend:8000")
    INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN")
    PREFERRED_URL_SCHEME = "https"
    SESSION_COOKIE_NAME = "DISCUSSION_SESSID"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Strict"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", True)
    SESSION_IDLE_TIMEOUT_SECONDS = int(os.getenv("SESSION_IDLE_TIMEOUT_SECONDS", str(30 * 60)))
    FORCE_HTTPS = _env_bool("FORCE_HTTPS", True)
    TRUST_PROXY_HEADERS = _env_bool("TRUST_PROXY_HEADERS", False)
    HSTS_MAX_AGE_SECONDS = int(os.getenv("HSTS_MAX_AGE_SECONDS", str(365 * 24 * 60 * 60)))
    HSTS_INCLUDE_SUBDOMAINS = _env_bool("HSTS_INCLUDE_SUBDOMAINS", False)
    SHOW_PASSWORD_RESET_LINKS = _env_bool("SHOW_PASSWORD_RESET_LINKS", False)
