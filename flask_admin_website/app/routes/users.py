from flask import render_template, request

from . import main_bp
from ..auth import login_required
from ..auth.session import csrf_token, verify_csrf
from ..services.users import create_user, delete_user, get_users_by_role


@main_bp.route("/users", methods=("GET", "POST"))
@login_required
def users():
    error = ""
    success = ""

    if request.method == "POST":
        verify_csrf()
        action = request.form.get("action", "")

        if action == "create":
            name = request.form.get("user_name", "").strip()
            email = request.form.get("user_email", "").strip()
            password = request.form.get("password", "")
            is_moderator = request.form.get("role", "0") == "1"

            try:
                create_user(name, email, password, is_moderator)
                role = "Moderator" if is_moderator else "Student"
                success = f'{role} "{name}" created successfully.'
            except ValueError as exc:
                error = str(exc)
            except Exception as exc:
                error = f"Could not create user: {exc}"

        elif action == "delete":
            user_id = int(request.form.get("user_id", "0") or 0)
            try:
                delete_user(user_id)
                success = "User deleted."
            except ValueError as exc:
                error = str(exc)
            except Exception as exc:
                error = f"Could not delete user: {exc}"

    return render_template(
        "users.html",
        moderators=get_users_by_role(True),
        students=get_users_by_role(False),
        csrf_token=csrf_token(),
        error=error,
        success=success,
    )
