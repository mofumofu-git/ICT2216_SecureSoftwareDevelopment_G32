from flask import render_template, request

from . import main_bp
from ..auth import login_required
from ..auth.session import csrf_token, verify_csrf
from ..services.modules import (
    create_module,
    delete_module,
    get_module_page_data,
    update_module_moderators,
)


@main_bp.route("/modules", methods=("GET", "POST"))
@login_required
def modules():
    error = ""
    success = ""

    if request.method == "POST":
        verify_csrf()
        action = request.form.get("action", "")

        if action == "create":
            name = request.form.get("module_name", "").strip()
            if not name:
                error = "Module name is required."
            else:
                try:
                    create_module(name)
                    success = f'Module "{name}" created.'
                except Exception as exc:
                    error = f"Could not create module: {exc}"

        elif action == "update_staff":
            module_id = int(request.form.get("module_id", "0") or 0)
            moderator_ids = [int(v) for v in request.form.getlist("moderator_ids") if v.isdigit()]
            if module_id <= 0:
                error = "Invalid module."
            else:
                try:
                    update_module_moderators(module_id, moderator_ids)
                    success = "Moderator assignments saved."
                except Exception as exc:
                    error = f"Could not update moderators: {exc}"

        elif action == "delete":
            module_id = int(request.form.get("module_id", "0") or 0)
            if module_id <= 0:
                error = "Invalid module."
            else:
                try:
                    delete_module(module_id)
                    success = "Module deleted."
                except Exception as exc:
                    error = f"Could not delete module: {exc}"

    modules, moderator_users = get_module_page_data()
    return render_template(
        "modules.html",
        modules=modules,
        moderator_users=moderator_users,
        csrf_token=csrf_token(),
        error=error,
        success=success,
    )
