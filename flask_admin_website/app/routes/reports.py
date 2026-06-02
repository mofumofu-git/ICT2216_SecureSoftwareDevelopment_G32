from flask import render_template, request

from . import main_bp
from ..auth import login_required
from ..auth.session import csrf_token, verify_csrf
from ..services.reports import (
    delete_reported_comment,
    delete_reported_thread,
    dismiss_report,
    get_report,
    get_reports,
)


@main_bp.route("/reports", methods=("GET", "POST"))
@login_required
def reports():
    error = ""
    success = ""

    if request.method == "POST":
        verify_csrf()
        action = request.form.get("action", "")
        report_id = int(request.form.get("report_id", "0") or 0)
        report = get_report(report_id) if report_id > 0 else None

        if report is None and action:
            error = "Report not found."
        elif action == "dismiss":
            try:
                dismiss_report(report)
                success = "Report dismissed."
            except Exception as exc:
                error = f"Could not dismiss report: {exc}"
        elif action == "delete_thread":
            if report["target_type"] != "thread":
                error = "Invalid action for this report type."
            else:
                try:
                    delete_reported_thread(report)
                    success = "Thread deleted and all related reports resolved."
                except Exception as exc:
                    error = f"Could not delete thread: {exc}"
        elif action == "delete_comment":
            if report["target_type"] != "comment":
                error = "Invalid action for this report type."
            else:
                try:
                    delete_reported_comment(report)
                    success = "Comment deleted and all related reports resolved."
                except Exception as exc:
                    error = f"Could not delete comment: {exc}"

    reports = get_reports()
    open_count = sum(1 for report in reports if not report["is_resolved"])
    return render_template(
        "reports.html",
        reports=reports,
        open_count=open_count,
        csrf_token=csrf_token(),
        error=error,
        success=success,
    )
