from flask import Flask

from .security_utils.data_protection import validate_configuration
from .db import close_db
from .rpc import rpc_bp
from .logs_monitoring.security_event_logger import configure_security_logging


def create_app():
    validate_configuration()
    app = Flask(__name__)
    app.config.from_object("app.config.Config")
    for config_name, environment_name in (
        ("SECRET_KEY", "FLASK_SECRET_KEY"),
        ("INTERNAL_TOKEN", "INTERNAL_TOKEN"),
    ):
        if not str(app.config.get(config_name) or "").strip():
            raise RuntimeError(f"{environment_name} must be set to a non-empty secret.")

    configure_security_logging(app, "discussion_backend")
    app.teardown_appcontext(close_db)
    app.register_blueprint(rpc_bp)

    return app
