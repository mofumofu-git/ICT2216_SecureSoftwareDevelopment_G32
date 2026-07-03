from flask import Blueprint

main_bp = Blueprint("main", __name__)

from . import account, dashboard, modules, security_logs, users  # noqa: E402,F401
