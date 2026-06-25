from flask import Flask, current_app

from .auth import auth_bp, current_user
from .db import close_db
from .routes import main_bp
from .security_controls import register_security_controls


def create_app():
    app = Flask(__name__)
    app.config.from_object("app.config.Config")

    app.teardown_appcontext(close_db)
    register_security_controls(app, login_endpoint="auth.login", session_key="user_id")
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.context_processor
    def inject_user():
        user = current_user()
        nav_modules = []
        if user is not None:
            from .services.modules import module_service

            try:
                nav_modules = module_service.get_modules(user_id=user["id"])
            except Exception:
                current_app.logger.exception("Could not load navigation modules")
        return {"current_user": user, "nav_modules": nav_modules}

    return app
