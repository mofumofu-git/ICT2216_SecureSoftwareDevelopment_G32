from flask import render_template, request

from . import main_bp
from ..auth import login_required
from ..auth.session import csrf_token, verify_csrf
from ..services.content import delete_comment, delete_thread, get_comments, get_threads


@main_bp.route("/content", methods=("GET", "POST"))
@login_required
def content():
    error = ""
    success = ""

    if request.method == "POST":
        verify_csrf()
        action = request.form.get("action", "")

        if action == "delete_thread":
            thread_id = int(request.form.get("thread_id", "0") or 0)
            try:
                delete_thread(thread_id)
                success = "Thread deleted."
            except Exception as exc:
                error = f"Could not delete thread: {exc}"

        elif action == "delete_comment":
            comment_id = int(request.form.get("comment_id", "0") or 0)
            try:
                delete_comment(comment_id)
                success = "Comment marked as deleted."
            except Exception as exc:
                error = f"Could not delete comment: {exc}"

    return render_template(
        "content.html",
        threads=get_threads(),
        comments=get_comments(),
        csrf_token=csrf_token(),
        error=error,
        success=success,
    )
