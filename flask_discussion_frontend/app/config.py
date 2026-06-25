import os


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-change-me")
    BACKEND_URL = os.getenv("BACKEND_URL", "http://discussion_backend:8000")
    INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN", "dev-internal-token-change-me")
