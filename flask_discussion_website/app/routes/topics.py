from flask import abort, redirect, render_template, request, url_for

from . import main_bp
from ..auth import current_user, login_required
from ..services.modules import get_module, is_module_moderator
from ..services.threads import create_thread, get_threads
from ..services.topics import create_topic, delete_topic, get_topic, get_topics, update_topic


@main_bp.route("/modules/<int:module_id>/topics")
@login_required
def topics(module_id):
    user = current_user()
    module = get_module(module_id)
    if module is None:
        abort(404)

    search = request.args.get("q", "").strip()
    topics = get_topics(module_id, search=search or None)
    can_create_topic = is_module_moderator(module_id, user["id"])
    return render_template(
        "topics.html",
        module=module,
        topics=topics,
        can_create_topic=can_create_topic,
        search=search,
    )


@main_bp.route("/modules/<int:module_id>/topics/create", methods=("POST",))
@login_required
def create_topic_route(module_id):
    user = current_user()
    module = get_module(module_id)
    if module is None:
        abort(404)
    if not is_module_moderator(module_id, user["id"]):
        abort(403)

    name = request.form.get("topic_name", "").strip()
    if not name or len(name) > 128:
        abort(400)

    create_topic(module_id, user["id"], name)
    return redirect(url_for("main.topics", module_id=module_id))


@main_bp.route("/topics/<int:topic_id>/delete", methods=("POST",))
@login_required
def delete_topic_route(topic_id):
    user = current_user()
    topic = get_topic(topic_id)
    if topic is None:
        abort(404)

    result = delete_topic(topic_id, user["id"])
    if result == "forbidden":
        abort(403)

    return redirect(url_for("main.topics", module_id=topic["module_id"]))


@main_bp.route("/topics/<int:topic_id>/edit", methods=("POST",))
@login_required
def edit_topic_route(topic_id):
    user = current_user()
    topic = get_topic(topic_id)
    if topic is None:
        abort(404)

    name = request.form.get("topic_name", "").strip()
    if not name or len(name) > 128:
        abort(400)

    result = update_topic(topic_id, user["id"], name)
    if result == "forbidden":
        abort(403)

    return redirect(url_for("main.topics", module_id=topic["module_id"]))


@main_bp.route("/topics/<int:topic_id>/threads")
@login_required
def topic_threads(topic_id):
    user = current_user()
    topic = get_topic(topic_id)
    if topic is None:
        abort(404)

    search = request.args.get("q", "").strip()
    filter_by = request.args.get("filter", "all")
    sort_by = request.args.get("sort", "newest")
    allowed_filters = {"all", "mine", "unanswered", "answered"}
    allowed_sorts = {"newest", "oldest", "most_liked", "most_replies"}
    if filter_by not in allowed_filters:
        filter_by = "all"
    if sort_by not in allowed_sorts:
        sort_by = "newest"

    threads = get_threads(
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
        search=search,
        filter_by=filter_by,
        sort_by=sort_by,
        user=user,
    )


@main_bp.route("/topics/<int:topic_id>/threads/create", methods=("POST",))
@login_required
def create_thread_route(topic_id):
    user = current_user()
    topic = get_topic(topic_id)
    if topic is None:
        abort(404)

    title = request.form.get("thread_title", "").strip()
    body = request.form.get("thread_body", "").strip()
    if not title or len(title) > 128:
        abort(400)
    if not body or len(body) > 2048:
        abort(400)

    thread_id = create_thread(topic_id, user["id"], title, body)
    return redirect(url_for("main.thread", thread_id=thread_id))
