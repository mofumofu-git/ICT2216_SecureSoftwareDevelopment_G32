from flask import redirect, render_template, request, url_for

from . import main_bp
from ..auth import current_user, login_required
from ..services.modules import get_modules


@main_bp.route("/")
def index():
    if current_user() is None:
        return redirect(url_for("auth.login"))
    return redirect(url_for("main.modules"))


@main_bp.route("/modules")
@login_required
def modules():
    search = request.args.get("q", "").strip()
    modules = get_modules(search=search or None)
    return render_template("modules.html", modules=modules, search=search)
