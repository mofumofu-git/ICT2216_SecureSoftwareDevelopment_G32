from flask import abort, redirect, render_template, request, url_for

from . import main_bp
from ..auth import current_user, login_required
from ..security_utils.validation import normalize_search_query
from ..services.threads import thread_service
from ..services.topics import topic_service


@main_bp.route("/modules/<int:module_id>/topics")
@login_required
def topics(module_id):
    user = current_user()
    try:
        search = normalize_search_query(request.args.get("q", ""))
    except ValueError:
        abort(400)
    status, data = topic_service.get_topics_page_data(module_id, user["id"], search=search or None)
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    return render_template(
        "topics.html",
        module=data["module"],
        topics=data["topics"],
        can_create_topic=data["can_create_topic"],
        search=search or "",
    )


@main_bp.route("/modules/<int:module_id>/topics/create", methods=("POST",))
@login_required
def create_topic_route(module_id):
    user = current_user()
    name = request.form.get("topic_name", "").strip()

    result = topic_service.create_topic(module_id, user["id"], name)
    if result == "not_found":
        abort(404)
    if result == "forbidden":
        abort(403)
    if result == "invalid":
        abort(400)

    return redirect(url_for("main.topics", module_id=module_id))


@main_bp.route("/topics/<int:topic_id>/delete", methods=("POST",))
@login_required
def delete_topic_route(topic_id):
    user = current_user()
    status, topic = topic_service.get_topic_for_user(topic_id, user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    result = topic_service.delete_topic(topic_id, user["id"])
    if result == "forbidden":
        abort(403)

    return redirect(url_for("main.topics", module_id=topic["module_id"]))


@main_bp.route("/topics/<int:topic_id>/edit", methods=("POST",))
@login_required
def edit_topic_route(topic_id):
    user = current_user()
    status, topic = topic_service.get_topic_for_user(topic_id, user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    name = request.form.get("topic_name", "").strip()

    result = topic_service.update_topic(topic_id, user["id"], name)
    if result == "forbidden":
        abort(403)
    if result == "invalid":
        abort(400)

    return redirect(url_for("main.topics", module_id=topic["module_id"]))


@main_bp.route("/topics/<int:topic_id>/threads")
@login_required
def topic_threads(topic_id):
    user = current_user()
    status, topic = topic_service.get_topic_for_user(topic_id, user["id"])
    if status == "not_found":
        abort(404)
    if status == "forbidden":
        abort(403)

    try:
        search = normalize_search_query(request.args.get("q", ""))
    except ValueError:
        abort(400)
    filter_by = request.args.get("filter", "all")
    sort_by = request.args.get("sort", "newest")
    allowed_filters = {"all", "mine", "unanswered", "answered"}
    allowed_sorts = {"newest", "oldest", "most_liked", "most_replies"}
    if filter_by not in allowed_filters:
        filter_by = "all"
    if sort_by not in allowed_sorts:
        sort_by = "newest"

    threads = thread_service.get_threads(
        topic_id=topic_id,
        search=search or None,
        filter_by=filter_by,
        sort_by=sort_by,
        user_id=user["id"],
    )
    return render_template(
        "discussions.html",
        topic=topic,
        threads=threads,
        search=search or "",
        filter_by=filter_by,
        sort_by=sort_by,
        user=user,
    )


@main_bp.route("/topics/<int:topic_id>/threads/create", methods=("POST",))
@login_required
def create_thread_route(topic_id):
    user = current_user()
    title = request.form.get("thread_title", "").strip()
    body = request.form.get("thread_body", "").strip()

    thread_id = thread_service.create_thread(topic_id, user["id"], title, body)
    if thread_id == "not_found":
        abort(404)
    if thread_id == "forbidden":
        abort(403)
    if thread_id == "invalid":
        abort(400)

    return redirect(url_for("main.thread", thread_id=thread_id))
