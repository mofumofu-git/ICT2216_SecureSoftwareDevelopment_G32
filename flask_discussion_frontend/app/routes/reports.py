from flask import abort, redirect, render_template, url_for

from . import main_bp
from ..auth import current_user, login_required
from ..services.reports import report_service


@main_bp.route("/moderator/reports")
@login_required
def moderator_reports():
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    report_groups = report_service.get_report_groups_for_moderator(user["id"])
    return render_template("moderator_reports.html", report_groups=report_groups)


@main_bp.route("/moderator/reports/<int:report_id>/hide-comment", methods=("POST",))
@login_required
def moderator_hide_comment(report_id):
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    result = report_service.hide_reported_comment(report_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "invalid_target":
        abort(400)

    return redirect(url_for("main.moderator_reports"))


@main_bp.route("/moderator/reports/<int:report_id>/delete-comment", methods=("POST",))
@login_required
def moderator_delete_comment(report_id):
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    result = report_service.delete_reported_comment(report_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "invalid_target":
        abort(400)

    return redirect(url_for("main.moderator_reports"))


@main_bp.route("/moderator/reports/<int:report_id>/delete-thread", methods=("POST",))
@login_required
def moderator_delete_thread(report_id):
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    result = report_service.delete_reported_thread(report_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "invalid_target":
        abort(400)

    return redirect(url_for("main.moderator_reports"))


@main_bp.route("/moderator/reports/<int:report_id>/dismiss", methods=("POST",))
@login_required
def moderator_dismiss_report(report_id):
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    result = report_service.dismiss_report(report_id, user["id"])
    if result == "not_found":
        abort(404)

    return redirect(url_for("main.moderator_reports"))
