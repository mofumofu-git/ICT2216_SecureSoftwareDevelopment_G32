from flask import Flask

from .db import close_db
from .rpc import rpc_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")

    app.teardown_appcontext(close_db)
    app.register_blueprint(rpc_bp)

    return app
