from flask import current_app, render_template, request

from . import main_bp
from ..auth import login_required
from ..logs_monitoring.security_event_logger import log_security_event
from ..services.modules import module_service


@main_bp.route("/modules", methods=("GET", "POST"))
@login_required
def modules():
    error = ""
    success = ""

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "create":
            name = request.form.get("module_name", "").strip()
            programs = [p.strip() for p in request.form.getlist("module_programs") if p.strip()]
            try:
                created_module_id = module_service.create_module(name, programs)
                _log_admin_action("create_module", "success", target_module_id=created_module_id)
                success = f'Module "{name}" created.'
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin module creation failed")
                error = "Could not create module. Please try again."

        elif action == "edit":
            module_id = _form_int("module_id")
            code = request.form.get("module_code", "").strip()
            name = request.form.get("module_name", "").strip()
            description = request.form.get("module_description", "").strip()
            programs = [p.strip() for p in request.form.getlist("module_programs") if p.strip()]
            try:
                module_service.update_module(module_id, code, name, description, programs)
                success = "Module details saved."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin module update failed")
                error = "Could not update module. Please try again."

        elif action == "update_staff":
            module_id = _form_int("module_id")
            moderator_ids = [int(v) for v in request.form.getlist("moderator_ids") if v.isdigit()]
            try:
                module_service.update_module_moderators(module_id, moderator_ids)
                _log_admin_action(
                    "update_module_moderators",
                    "success",
                    target_module_id=module_id,
                    assignment_count=len(moderator_ids),
                )
                success = "Moderator assignments saved."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin module moderator update failed")
                error = "Could not update moderators. Please try again."

        elif action == "update_access":
            module_id = _form_int("module_id")
            user_ids = [int(v) for v in request.form.getlist("user_ids") if v.isdigit()]
            try:
                module_service.update_module_access_users(module_id, user_ids)
                _log_admin_action(
                    "update_module_access",
                    "success",
                    target_module_id=module_id,
                    assignment_count=len(user_ids),
                )
                success = "Module access saved."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin module access update failed")
                error = "Could not update module access. Please try again."

        elif action == "delete":
            module_id = _form_int("module_id")
            try:
                module_service.delete_module(module_id)
                _log_admin_action("delete_module", "success", target_module_id=module_id)
                success = "Module deleted."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin module deletion failed")
                error = "Could not delete module. Please try again."

    modules, moderator_users, program_options = module_service.get_module_page_data()
    return render_template(
        "modules.html",
        modules=modules,
        moderator_users=moderator_users,
        program_options=program_options,
        error=error,
        success=success,
    )


def _form_int(field_name):
    try:
        return int(request.form.get(field_name, "0") or 0)
    except ValueError:
        return 0


def _log_admin_action(action, outcome, **details):
    log_security_event(
        "admin_action",
        outcome=outcome,
        action=action,
        **details,
    )
