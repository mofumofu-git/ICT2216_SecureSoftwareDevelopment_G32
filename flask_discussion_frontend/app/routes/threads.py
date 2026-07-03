from flask import abort, redirect, render_template, request, url_for

from . import main_bp
from ..auth import current_user, login_required
from ..services.comments import comment_service
from ..services.engagement import engagement_service
from ..services.reports import report_service
from ..services.threads import thread_service


@main_bp.route("/thread/<int:thread_id>", methods=("GET", "POST"))
@login_required
def thread(thread_id):
    user = current_user()
    status, page_data = thread_service.get_thread_page_data(thread_id, user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    error = ""
    if request.method == "POST":
        body = request.form.get("body", "").strip()
        reply_to_id = _form_int("reply_to_id")

        if not body or len(body) > 2048:
            error = "Comment is required and must be 2048 characters or fewer."
        else:
            result = comment_service.create_comment(thread_id, user["id"], body, reply_to_id)
            if result == "not_found":
                abort(404)
            if result == "forbidden":
                abort(403)
            if result == "invalid":
                abort(400)
            return redirect(url_for("main.thread", thread_id=thread_id) + "#replies")

    comments, reply_count = comment_service.get_comments(thread_id, viewer_id=user["id"])
    has_best_answer = comment_service.has_best_answer(comments)
    return render_template(
        "thread.html",
        thread=page_data["thread"],
        comments=comments,
        reply_count=reply_count,
        error=error,
        can_moderate_thread=page_data["can_moderate_thread"],
        can_select_best_answer=page_data["can_select_best_answer"],
        has_best_answer=has_best_answer,
    )


@main_bp.route("/thread/<int:thread_id>/delete", methods=("POST",))
@login_required
def delete_thread_route(thread_id):
    user = current_user()
    status, thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    topic_id = int(thread_row["topic_id"])
    result = thread_service.delete_thread(thread_id, user["id"])
    if result == "forbidden":
        abort(403)

    return redirect(url_for("main.topic_threads", topic_id=topic_id))


@main_bp.route("/thread/<int:thread_id>/edit", methods=("POST",))
@login_required
def edit_thread_route(thread_id):
    user = current_user()
    status, thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    title = request.form.get("thread_title", "").strip()
    body = request.form.get("thread_body", "").strip()

    result = thread_service.update_thread(thread_id, user["id"], title, body)
    if result == "forbidden":
        abort(403)
    if result == "invalid":
        abort(400)

    return redirect(url_for("main.thread", thread_id=thread_id))


@main_bp.route("/thread/<int:thread_id>/comments/<int:comment_id>/hide", methods=("POST",))
@login_required
def hide_comment_route(thread_id, comment_id):
    user = current_user()
    status, _thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)
    if not comment_service.comment_belongs_to_thread(comment_id, thread_id):
        abort(404)

    result = comment_service.hide_comment(comment_id, user["id"])
    if result == "forbidden":
        abort(403)
    if result == "not_found":
        abort(404)

    return redirect(url_for("main.thread", thread_id=thread_id) + f"#comment-{comment_id}")


@main_bp.route("/thread/<int:thread_id>/comments/<int:comment_id>/delete", methods=("POST",))
@login_required
def delete_comment_route(thread_id, comment_id):
    user = current_user()
    status, _thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)
    if not comment_service.comment_belongs_to_thread(comment_id, thread_id):
        abort(404)

    result = comment_service.delete_comment(comment_id, user["id"])
    if result == "forbidden":
        abort(403)
    if result == "not_found":
        abort(404)

    return redirect(url_for("main.thread", thread_id=thread_id) + "#replies")


@main_bp.route("/thread/<int:thread_id>/comments/<int:comment_id>/edit", methods=("POST",))
@login_required
def edit_comment_route(thread_id, comment_id):
    user = current_user()
    status, _thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)
    if not comment_service.comment_belongs_to_thread(comment_id, thread_id):
        abort(404)

    body = request.form.get("comment_body", "").strip()
    if not body or len(body) > 2048:
        abort(400)

    result = comment_service.update_comment(comment_id, user["id"], body)
    if result == "forbidden":
        abort(403)
    if result == "invalid":
        abort(400)
    if result == "not_found":
        abort(404)

    return redirect(url_for("main.thread", thread_id=thread_id) + f"#comment-{comment_id}")


@main_bp.route("/thread/<int:thread_id>/like", methods=("POST",))
@login_required
def like(thread_id):
    user = current_user()
    target_type = request.form.get("target_type", "")
    target_id = _form_int("target_id")

    if target_type not in {"thread", "comment"} or target_id <= 0:
        abort(400)

    status, _thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    if target_type == "thread" and target_id != thread_id:
        abort(400)
    if target_type == "comment" and not comment_service.comment_belongs_to_thread(target_id, thread_id):
        abort(400)

    result = engagement_service.cast_like(target_type, target_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "forbidden":
        abort(403)

    anchor = "#replies"
    if target_type == "comment":
        anchor = f"#comment-{target_id}"

    return redirect(url_for("main.thread", thread_id=thread_id) + anchor)


@main_bp.route("/thread/<int:thread_id>/report", methods=("POST",))
@login_required
def report(thread_id):
    user = current_user()
    target_type = request.form.get("target_type", "")
    target_id = _form_int("target_id")
    reason = request.form.get("reason", "").strip()

    if target_type not in {"thread", "comment"} or target_id <= 0:
        abort(400)
    if not reason or len(reason) > 512:
        abort(400)

    status, _thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    if target_type == "thread" and target_id != thread_id:
        abort(400)
    if target_type == "comment" and not comment_service.comment_belongs_to_thread(target_id, thread_id):
        abort(400)

    result = report_service.submit_report(target_type, target_id, user["id"], reason)
    if result == "not_found":
        abort(404)
    if result == "forbidden":
        abort(403)
    if result == "invalid":
        abort(400)

    anchor = "#replies"
    if target_type == "comment":
        anchor = f"#comment-{target_id}"

    return redirect(url_for("main.thread", thread_id=thread_id) + anchor)


@main_bp.route("/thread/<int:thread_id>/best-answer/<int:comment_id>", methods=("POST",))
@login_required
def select_best_answer(thread_id, comment_id):
    user = current_user()
    status, _thread_row = thread_service.get_thread_for_user(thread_id, user["id"], viewer_id=user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    result = comment_service.select_best_answer(thread_id, comment_id, user["id"])
    if result == "not_found":
        abort(404)
    if result == "forbidden":
        abort(403)
    if result == "already_selected":
        abort(400)

    return redirect(url_for("main.thread", thread_id=thread_id) + f"#comment-{comment_id}")


def _form_int(field_name):
    try:
        return int(request.form.get(field_name, "0") or 0)
    except (TypeError, ValueError):
        abort(400)
