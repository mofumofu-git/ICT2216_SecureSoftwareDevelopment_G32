from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from .logs_monitoring.activity_audit_logger import configure_activity_logging
from .auth import auth_bp, current_admin
from .routes import main_bp
from .security_controls import register_security_controls
from .logs_monitoring.security_event_logger import configure_security_logging


def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")
    if app.config.get("TRUST_PROXY_HEADERS", False):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    for config_name, environment_name in (
        ("SECRET_KEY", "FLASK_SECRET_KEY"),
        ("INTERNAL_TOKEN", "INTERNAL_TOKEN"),
    ):
        if not str(app.config.get(config_name) or "").strip():
            raise RuntimeError(f"{environment_name} must be set to a non-empty secret.")

    configure_security_logging(
        app,
        "admin_frontend",
        actor_session_key="admin_id",
    )
    configure_activity_logging(
        app,
        "admin_frontend",
        actor_session_key="admin_id",
    )
    register_security_controls(
        app,
        login_endpoint="auth.login",
        session_key="admin_id",
        authenticated_endpoint="main.dashboard",
    )
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.context_processor
    def inject_admin_context():
        admin = current_admin()
        return {
            "current_admin": admin,
        }

    return app
