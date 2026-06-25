from flask import Blueprint

main_bp = Blueprint("main", __name__)

from . import account, history, modules, reports, threads, topics  # noqa: E402,F401
