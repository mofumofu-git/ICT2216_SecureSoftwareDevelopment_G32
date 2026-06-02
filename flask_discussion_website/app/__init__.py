from flask import Flask

from .auth import auth_bp, current_user
from .db import close_db
from .routes import main_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")

    app.teardown_appcontext(close_db)
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.context_processor
    def inject_user():
        user = current_user()
        nav_modules = []
        if user is not None:
            from .services.modules import get_modules

            nav_modules = get_modules()
        return {"current_user": user, "nav_modules": nav_modules}

    return app
