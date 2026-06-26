from flask import current_app, render_template, request

from . import main_bp
from ..auth import login_required
from ..services.users import user_service


@main_bp.route("/users", methods=("GET", "POST"))
@login_required
def users():
    error = ""
    success = ""

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "create":
            name = request.form.get("user_name", "").strip()
            email = request.form.get("user_email", "").strip()
            password = request.form.get("password", "")
            enrolled_program = request.form.get("enrolled_program", "").strip()
            cohort = request.form.get("cohort", "").strip()

            try:
                user_service.create_user(name, email, password, False, enrolled_program, cohort)
                success = f'User "{name}" created successfully.'
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin user creation failed")
                error = "Could not create user. Please try again."

        elif action == "set_role":
            user_id = _form_int("user_id")
            is_moderator = request.form.get("is_moderator", "0") == "1"
            try:
                user_service.update_user_moderator_status(user_id, is_moderator)
                success = "User role updated."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin user role update failed")
                error = "Could not update user role. Please try again."

        elif action == "update_details":
            user_id = _form_int("user_id")
            name = request.form.get("user_name", "").strip()
            email = request.form.get("user_email", "").strip()
            enrolled_program = request.form.get("enrolled_program", "").strip()
            cohort = request.form.get("cohort", "").strip()
            try:
                user_service.update_user_details(user_id, name, email, enrolled_program, cohort)
                success = "User details updated."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin user detail update failed")
                error = "Could not update user details. Please try again."

        elif action == "set_status":
            user_id = _form_int("user_id")
            account_status = request.form.get("account_status", "active")
            try:
                user_service.update_user_account_status(user_id, account_status)
                success = "User account status updated."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin user status update failed")
                error = "Could not update account status. Please try again."

        elif action == "delete":
            user_id = _form_int("user_id")
            try:
                user_service.delete_user(user_id)
                success = "User deleted."
            except ValueError as exc:
                error = str(exc)
            except Exception:
                current_app.logger.exception("Admin user deletion failed")
                error = "Could not delete user. Please try again."

    return render_template(
        "users.html",
        users=user_service.get_users(),
        error=error,
        success=success,
    )


def _form_int(field_name):
    try:
        return int(request.form.get(field_name, "0") or 0)
    except ValueError:
        return 0
