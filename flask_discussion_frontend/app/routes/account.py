import logging

from flask import render_template, request, session

from . import main_bp
from ..auth import current_user, login_required
from ..auth.services import auth_service
from ..logs_monitoring.security_event_logger import log_security_event
from ..services.account import account_service
from ..services.history import history_service


@main_bp.route("/account", methods=("GET", "POST"))
@login_required
def account():
    user = current_user()
    account_row = account_service.get_user_account(user["id"])
    profile_error = ""
    profile_success = ""
    password_error = ""
    password_success = ""

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "profile":
            name = request.form.get("user_name", "").strip()
            email = request.form.get("user_email", "").strip()
            enrolled_program = request.form.get("enrolled_program", "").strip() or "PROGRAM_PLACEHOLDER"
            cohort = request.form.get("cohort", "").strip() or "COHORT_PLACEHOLDER"
            existing_user = auth_service.get_user_by_email(email) if email else None

            if not name or not email:
                profile_error = "Name and email are required."
            elif len(name) > 64:
                profile_error = "Name must be 64 characters or fewer."
            elif len(email) > 120:
                profile_error = "Email must be 120 characters or fewer."
            elif len(enrolled_program) > 64:
                profile_error = "Program must be 64 characters or fewer."
            elif len(cohort) > 32:
                profile_error = "Cohort must be 32 characters or fewer."
            elif existing_user is not None and int(existing_user["user_id"]) != int(user["id"]):
                profile_error = "Another account already uses that email."
            else:
                try:
                    account_service.update_user_profile(user["id"], name, email, enrolled_program, cohort)
                    account_row = account_service.get_user_account(user["id"])
                    session["email"] = account_row.user_email
                    session["display_name"] = account_row.user_name
                    session["initial"] = account_row.user_name[:1].upper() or "U"
                    profile_success = "Profile updated."
                except ValueError as exc:
                    profile_error = str(exc)

        elif action == "password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")
            try:
                account_row = account_service.change_user_password(
                    user["id"],
                    current_password,
                    new_password,
                    confirm_password,
                )
                password_success = "Password changed."
            except ValueError as exc:
                password_error = str(exc)

            log_security_event(
                "account_security_change",
                outcome="success" if password_success else "failure",
                level=logging.INFO if password_success else logging.WARNING,
                actor_type="user",
                actor_id=user["id"],
                action="change_password",
                reason=None if password_success else "credential_or_policy_failure",
            )

    return render_template(
        "account.html",
        account=account_row,
        profile_error=profile_error,
        profile_success=profile_success,
        password_error=password_error,
        password_success=password_success,
    )


@main_bp.route("/contributions")
@login_required
def contributions():
    user = current_user()
    account_row = account_service.get_user_account(user["id"])
    summary = account_service.get_user_contribution_summary(user["id"])
    threads, comments = history_service.get_user_history(user["id"])
    return render_template(
        "contributions.html",
        account=account_row,
        summary=summary,
        threads=threads,
        comments=comments,
    )
