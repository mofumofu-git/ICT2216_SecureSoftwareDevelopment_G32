from flask import render_template, request, session

from . import main_bp
from ..auth import current_admin, login_required
from ..auth.session import csrf_token, verify_csrf
from ..services.account import (
    admin_email_exists,
    admin_name_exists,
    get_admin_account,
    update_admin_password,
    update_admin_profile,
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

            if not name or not email:
                profile_error = "Name and email are required."
            elif len(name) > 64:
                profile_error = "Name must be 64 characters or fewer."
            elif len(email) > 64:
                profile_error = "Email must be 64 characters or fewer."
            elif "@" not in email:
                profile_error = "Please enter a valid email address."
            elif admin_name_exists(name, admin["id"]):
                profile_error = "Another admin already uses that name."
            elif admin_email_exists(email, admin["id"]):
                profile_error = "Another admin already uses that email."
            else:
                update_admin_profile(admin["id"], name, email)
                session["admin_name"] = name
                session["admin_email"] = email
                profile_success = "Profile updated."
                account_row = get_admin_account(admin["id"])

        elif action == "password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not current_password or not new_password or not confirm_password:
                password_error = "Please complete all password fields."
            elif current_password != account_row["admin_password"]:
                password_error = "Current password is incorrect."
            elif len(new_password) > 64:
                password_error = "Password must be 64 characters or fewer."
            elif new_password != confirm_password:
                password_error = "New passwords do not match."
            else:
                update_admin_password(admin["id"], new_password)
                password_success = "Password changed."
                account_row = get_admin_account(admin["id"])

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
