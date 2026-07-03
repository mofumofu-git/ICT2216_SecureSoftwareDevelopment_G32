from flask import abort, redirect, render_template, url_for

from . import main_bp
from ..logs_monitoring.activity_audit_logger import set_activity_identifiers
from ..auth import current_user, login_required
from ..logs_monitoring.security_event_logger import log_security_event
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

    target = report_service.get_report_target_for_moderator(report_id, user["id"], "comment")
    result = report_service.hide_reported_comment(report_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "invalid_target":
        abort(400)

    _set_report_activity_identifiers(report_id, target)
    _log_moderator_action("hide_comment", report_id, user["id"])
    return redirect(url_for("main.moderator_reports"))


@main_bp.route("/moderator/reports/<int:report_id>/delete-comment", methods=("POST",))
@login_required
def moderator_delete_comment(report_id):
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    target = report_service.get_report_target_for_moderator(report_id, user["id"], "comment")
    result = report_service.delete_reported_comment(report_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "invalid_target":
        abort(400)

    _set_report_activity_identifiers(report_id, target)
    _log_moderator_action("delete_comment", report_id, user["id"])
    return redirect(url_for("main.moderator_reports"))


@main_bp.route("/moderator/reports/<int:report_id>/delete-thread", methods=("POST",))
@login_required
def moderator_delete_thread(report_id):
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    target = report_service.get_report_target_for_moderator(report_id, user["id"], "thread")
    result = report_service.delete_reported_thread(report_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "invalid_target":
        abort(400)

    _set_report_activity_identifiers(report_id, target)
    _log_moderator_action("delete_thread", report_id, user["id"])
    return redirect(url_for("main.moderator_reports"))


@main_bp.route("/moderator/reports/<int:report_id>/dismiss", methods=("POST",))
@login_required
def moderator_dismiss_report(report_id):
    user = current_user()
    if not user["is_moderator"]:
        abort(403)

    target = report_service.get_report_target_for_moderator(report_id, user["id"])
    result = report_service.dismiss_report(report_id, user["id"])
    if result == "not_found":
        abort(404)

    _set_report_activity_identifiers(report_id, target)
    _log_moderator_action("dismiss_report", report_id, user["id"])
    return redirect(url_for("main.moderator_reports"))


def _log_moderator_action(action, report_id, moderator_id):
    log_security_event(
        "moderator_action",
        outcome="success",
        actor_id=moderator_id,
        action=action,
        target_report_id=report_id,
    )


def _set_report_activity_identifiers(report_id, target):
    identifiers = {"report_id": report_id}
    if target is not None:
        target_type = target.get("target_type")
        target_id = target.get("target_id")
        if target_type in {"thread", "comment"} and target_id is not None:
            identifiers[f"{target_type}_id"] = target_id
        if target.get("thread_id") is not None:
            identifiers["thread_id"] = target["thread_id"]
        if target.get("module_id") is not None:
            identifiers["module_id"] = target["module_id"]
    set_activity_identifiers(**identifiers)
