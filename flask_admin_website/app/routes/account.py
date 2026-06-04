from flask import render_template, request, session

from . import main_bp
from ..auth import current_admin, login_required
from ..auth.session import csrf_token, verify_csrf
from ..services.account import (
    change_admin_password,
    get_admin_account,
    update_admin_profile_details,
)
from ..services.dashboard import get_dashboard_stats


@main_bp.route("/account", methods=("GET", "POST"))
@login_required
def account():
    admin = current_admin()
    account_row = get_admin_account(admin["id"])
    profile_error = ""
    profile_success = ""
    password_error = ""
    password_success = ""

    if request.method == "POST":
        verify_csrf()
        action = request.form.get("action", "")

        if action == "profile":
            name = request.form.get("admin_name", "").strip()
            email = request.form.get("admin_email", "").strip()

            try:
                account_row = update_admin_profile_details(admin["id"], name, email)
                session["admin_name"] = account_row.admin_name
                session["admin_email"] = account_row.admin_email
                profile_success = "Profile updated."
            except ValueError as exc:
                profile_error = str(exc)

        elif action == "password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")

            try:
                account_row = change_admin_password(
                    admin["id"],
                    current_password,
                    new_password,
                    confirm_password,
                )
                password_success = "Password changed."
            except ValueError as exc:
                password_error = str(exc)

    return render_template(
        "account.html",
        account=account_row,
        stats=get_dashboard_stats(),
        csrf_token=csrf_token(),
        profile_error=profile_error,
        profile_success=profile_success,
        password_error=password_error,
        password_success=password_success,
    )
