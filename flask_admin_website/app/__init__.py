from flask import Flask

from .auth import auth_bp, current_admin
from .db import close_db
from .routes import main_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")

    app.teardown_appcontext(close_db)
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.context_processor
    def inject_admin_context():
        admin = current_admin()
        return {
            "current_admin": admin,
        }

    return app
