from flask import Blueprint

main_bp = Blueprint("main", __name__)

from . import account, content, dashboard, modules, reports, users  # noqa: E402,F401
