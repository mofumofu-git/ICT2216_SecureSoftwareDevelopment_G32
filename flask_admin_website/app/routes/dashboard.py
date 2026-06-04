from flask import redirect, render_template, url_for

from . import main_bp
from ..auth import current_admin, login_required
from ..services.dashboard import get_dashboard_stats


@main_bp.route("/")
def index():
    if current_admin() is None:
        return redirect(url_for("auth.login"))
    return redirect(url_for("main.dashboard"))


@main_bp.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", stats=get_dashboard_stats())
