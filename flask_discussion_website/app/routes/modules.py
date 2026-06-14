from flask import redirect, render_template, request, url_for

from . import main_bp
from ..auth import current_user, login_required
from ..services.modules import module_service


@main_bp.route("/")
def index():
    if current_user() is None:
        return redirect(url_for("auth.login"))
    return redirect(url_for("main.modules"))


@main_bp.route("/modules")
@login_required
def modules():
    user = current_user()
    search = request.args.get("q", "").strip()
    modules = module_service.get_modules(search=search or None, user_id=user["id"])
    return render_template("modules.html", modules=modules, search=search)
