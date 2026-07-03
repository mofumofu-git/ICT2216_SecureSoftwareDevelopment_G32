from flask import render_template, request, session

from . import main_bp
from ..auth import current_admin, login_required
from ..logs_monitoring.security_event_logger import log_security_event
from ..services.account import account_service
from ..services.dashboard import dashboard_service


@main_bp.route("/account", methods=("GET", "POST"))
@login_required
def account():
    admin = current_admin()
    account_row = account_service.get_admin_account(admin["id"])
    profile_error = ""
    profile_success = ""
    password_error = ""
    password_success = ""

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "profile":
            name = request.form.get("admin_name", "").strip()
            email = request.form.get("admin_email", "").strip()

            try:
                account_row = account_service.update_admin_profile_details(admin["id"], name, email)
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
                account_row = account_service.change_admin_password(
                    admin["id"],
                    current_password,
                    new_password,
                    confirm_password,
                )
                log_security_event(
                    "account_security_change",
                    outcome="success",
                    actor_type="administrator",
                    actor_id=admin["id"],
                    action="change_password",
                )
                password_success = "Password changed."
            except ValueError as exc:
                log_security_event(
                    "account_security_change",
                    outcome="failure",
                    actor_type="administrator",
                    actor_id=admin["id"],
                    action="change_password",
                    reason="credential_or_policy_failure",
                )
                password_error = str(exc)

    return render_template(
        "account.html",
        account=account_row,
        stats=dashboard_service.get_dashboard_stats(),
        profile_error=profile_error,
        profile_success=profile_success,
        password_error=password_error,
        password_success=password_success,
    )
