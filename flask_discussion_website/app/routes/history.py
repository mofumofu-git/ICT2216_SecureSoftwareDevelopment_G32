from flask import render_template

from . import main_bp
from ..auth import current_user, login_required
from ..services.history import get_user_history


@main_bp.route("/history")
@login_required
def history():
    user = current_user()
    threads, comments = get_user_history(user["id"])
    return render_template("history.html", threads=threads, comments=comments)
