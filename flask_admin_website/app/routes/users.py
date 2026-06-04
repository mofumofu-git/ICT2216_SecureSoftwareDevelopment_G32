from flask import redirect, render_template, request, url_for

from . import main_bp
from ..auth import login_required
from ..auth.session import csrf_token, verify_csrf
from ..services.users import create_user, delete_user, get_users_by_role, user_email_exists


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

            if not name or not email or not password:
                error = "All fields are required."
            elif len(email) > 32:
                error = "Email must be 32 characters or fewer."
            elif "@" not in email:
                error = "Please enter a valid email address."
            elif len(password) < 8:
                error = "Password must be at least 8 characters."
            # elif user_email_exists(email):
            #     error = "A user with that email already exists."
            else:
                try:
                    create_user(name, email, password, is_moderator)
                    role = "Moderator" if is_moderator else "Student"
                    success = f'{role} "{name}" created successfully.'
                except Exception as exc:
                    error = f"Could not create user: {exc}"

        elif action == "delete":
            user_id = int(request.form.get("user_id", "0") or 0)
            if user_id <= 0:
                error = "Invalid user."
            else:
                try:
                    delete_user(user_id)
                    success = "User deleted."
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
