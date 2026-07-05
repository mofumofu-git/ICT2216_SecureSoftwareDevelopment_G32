from flask import Flask

from .logs_monitoring.activity_audit_logger import configure_activity_logging
from .auth import auth_bp, current_admin
from .routes import main_bp
from .security_controls import register_security_controls
from .logs_monitoring.security_event_logger import configure_security_logging


def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")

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
