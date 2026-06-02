from flask import render_template, request, session

from . import main_bp
from ..auth import current_user, login_required
from ..auth.services import get_user_by_email
from ..services.account import (
    get_user_account,
    get_user_contribution_summary,
    update_user_password,
    update_user_profile,
)
from ..services.history import get_user_history


@main_bp.route("/account", methods=("GET", "POST"))
@login_required
def account():
    user = current_user()
    account_row = get_user_account(user["id"])
    summary = get_user_contribution_summary(user["id"])
    threads, comments = get_user_history(user["id"])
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
            existing_user = get_user_by_email(email) if email else None

            if not name or not email:
                profile_error = "Name and email are required."
            elif len(name) > 64:
                profile_error = "Name must be 64 characters or fewer."
            elif len(email) > 40:
                profile_error = "Email must be 40 characters or fewer."
            elif len(enrolled_program) > 64:
                profile_error = "Program must be 64 characters or fewer."
            elif len(cohort) > 32:
                profile_error = "Cohort must be 32 characters or fewer."
            elif existing_user is not None and int(existing_user["user_id"]) != int(user["id"]):
                profile_error = "Another account already uses that email."
            else:
                update_user_profile(user["id"], name, email, enrolled_program, cohort)
                session["email"] = email
                session["display_name"] = name
                session["initial"] = name[:1].upper() or "U"
                profile_success = "Profile updated."
                account_row = get_user_account(user["id"])

        elif action == "password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not current_password or not new_password or not confirm_password:
                password_error = "Please complete all password fields."
            elif current_password != account_row["user_password"]:
                password_error = "Current password is incorrect."
            elif len(new_password) > 64:
                password_error = "Password must be 64 characters or fewer."
            elif new_password != confirm_password:
                password_error = "New passwords do not match."
            else:
                update_user_password(user["id"], new_password)
                password_success = "Password changed."
                account_row = get_user_account(user["id"])

    return render_template(
        "account.html",
        account=account_row,
        summary=summary,
        threads=threads[:5],
        comments=comments[:5],
        profile_error=profile_error,
        profile_success=profile_success,
        password_error=password_error,
        password_success=password_success,
    )
