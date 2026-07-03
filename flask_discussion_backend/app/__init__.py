from flask import Flask

from .db import close_db
from .rpc import rpc_bp
from .logs_monitoring.security_event_logger import configure_security_logging


def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")

    configure_security_logging(app, "discussion_backend")
    app.teardown_appcontext(close_db)
    app.register_blueprint(rpc_bp)

    return app
