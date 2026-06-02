from flask import abort, redirect, render_template, request, url_for

from . import main_bp
from ..auth import current_user, login_required
from ..services.comments import (
    comment_belongs_to_thread,
    create_comment,
    delete_comment,
    get_comments,
    hide_comment,
    update_comment,
)
from ..services.engagement import cast_like
from ..services.modules import is_module_moderator
from ..services.reports import submit_report
from ..services.threads import delete_thread, get_thread, update_thread


@main_bp.route("/thread/<int:thread_id>", methods=("GET", "POST"))
@login_required
def thread(thread_id):
    user = current_user()
    thread_row = get_thread(thread_id, viewer_id=user["id"])
    if thread_row is None:
        abort(404)

    can_moderate_thread = is_module_moderator(int(thread_row["module_id"]), user["id"])

    error = ""
    if request.method == "POST":
        body = request.form.get("body", "").strip()
        reply_to_id = int(request.form.get("reply_to_id", "0") or 0)

        if not body or len(body) > 2048:
            error = "Comment is required and must be 2048 characters or fewer."
        else:
            create_comment(thread_id, user["id"], body, reply_to_id)
            return redirect(url_for("main.thread", thread_id=thread_id) + "#replies")

    comments, reply_count = get_comments(thread_id, viewer_id=user["id"])
    return render_template(
        "thread.html",
        thread=thread_row,
        comments=comments,
        reply_count=reply_count,
        error=error,
        can_moderate_thread=can_moderate_thread,
    )


@main_bp.route("/thread/<int:thread_id>/delete", methods=("POST",))
@login_required
def delete_thread_route(thread_id):
    user = current_user()
    thread_row = get_thread(thread_id, viewer_id=user["id"])
    if thread_row is None:
        abort(404)

    topic_id = int(thread_row["topic_id"])
    result = delete_thread(thread_id, user["id"])
    if result == "forbidden":
        abort(403)

    return redirect(url_for("main.topic_threads", topic_id=topic_id))


@main_bp.route("/thread/<int:thread_id>/edit", methods=("POST",))
@login_required
def edit_thread_route(thread_id):
    user = current_user()
    thread_row = get_thread(thread_id, viewer_id=user["id"])
    if thread_row is None:
        abort(404)

    title = request.form.get("thread_title", "").strip()
    body = request.form.get("thread_body", "").strip()
    if not title or len(title) > 128:
        abort(400)
    if not body or len(body) > 2048:
        abort(400)

    result = update_thread(thread_id, user["id"], title, body)
    if result == "forbidden":
        abort(403)

    return redirect(url_for("main.thread", thread_id=thread_id))


@main_bp.route("/thread/<int:thread_id>/comments/<int:comment_id>/hide", methods=("POST",))
@login_required
def hide_comment_route(thread_id, comment_id):
    user = current_user()
    if not comment_belongs_to_thread(comment_id, thread_id):
        abort(404)

    result = hide_comment(comment_id, user["id"])
    if result == "forbidden":
        abort(403)
    if result == "not_found":
        abort(404)

    return redirect(url_for("main.thread", thread_id=thread_id) + f"#comment-{comment_id}")


@main_bp.route("/thread/<int:thread_id>/comments/<int:comment_id>/delete", methods=("POST",))
@login_required
def delete_comment_route(thread_id, comment_id):
    user = current_user()
    if not comment_belongs_to_thread(comment_id, thread_id):
        abort(404)

    result = delete_comment(comment_id, user["id"])
    if result == "forbidden":
        abort(403)
    if result == "not_found":
        abort(404)

    return redirect(url_for("main.thread", thread_id=thread_id) + "#replies")


@main_bp.route("/thread/<int:thread_id>/comments/<int:comment_id>/edit", methods=("POST",))
@login_required
def edit_comment_route(thread_id, comment_id):
    user = current_user()
    if not comment_belongs_to_thread(comment_id, thread_id):
        abort(404)

    body = request.form.get("comment_body", "").strip()
    if not body or len(body) > 2048:
        abort(400)

    result = update_comment(comment_id, user["id"], body)
    if result == "forbidden":
        abort(403)
    if result == "not_found":
        abort(404)

    return redirect(url_for("main.thread", thread_id=thread_id) + f"#comment-{comment_id}")


@main_bp.route("/thread/<int:thread_id>/like", methods=("POST",))
@login_required
def like(thread_id):
    user = current_user()
    target_type = request.form.get("target_type", "")
    target_id = int(request.form.get("target_id", "0") or 0)

    if target_type not in {"thread", "comment"} or target_id <= 0:
        abort(400)

    thread_row = get_thread(thread_id, viewer_id=user["id"])
    if thread_row is None:
        abort(404)

    if target_type == "thread" and target_id != thread_id:
        abort(400)
    if target_type == "comment" and not comment_belongs_to_thread(target_id, thread_id):
        abort(400)

    result = cast_like(target_type, target_id, user["id"])
    if result == "not_found":
        abort(404)

    anchor = "#replies"
    if target_type == "comment":
        anchor = f"#comment-{target_id}"

    return redirect(url_for("main.thread", thread_id=thread_id) + anchor)


@main_bp.route("/thread/<int:thread_id>/report", methods=("POST",))
@login_required
def report(thread_id):
    user = current_user()
    target_type = request.form.get("target_type", "")
    target_id = int(request.form.get("target_id", "0") or 0)
    reason = request.form.get("reason", "").strip()

    if target_type not in {"thread", "comment"} or target_id <= 0:
        abort(400)
    if not reason or len(reason) > 512:
        abort(400)

    thread_row = get_thread(thread_id, viewer_id=user["id"])
    if thread_row is None:
        abort(404)

    if target_type == "thread" and target_id != thread_id:
        abort(400)
    if target_type == "comment" and not comment_belongs_to_thread(target_id, thread_id):
        abort(400)

    result = submit_report(target_type, target_id, user["id"], reason)
    if result == "not_found":
        abort(404)

    anchor = "#replies"
    if target_type == "comment":
        anchor = f"#comment-{target_id}"

    return redirect(url_for("main.thread", thread_id=thread_id) + anchor)
