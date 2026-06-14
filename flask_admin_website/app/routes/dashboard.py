from flask import redirect, render_template, url_for

from . import main_bp
from ..auth import current_admin, login_required
from ..services.dashboard import dashboard_service


@main_bp.route("/")
def index():
    return redirect(url_for("main.dashboard"))


@main_bp.route("/dashboard")
@login_required
def dashboard():
    return render_template(
        "dashboard.html",
        admin=current_admin(),
        stats=dashboard_service.get_dashboard_stats(),
    )
