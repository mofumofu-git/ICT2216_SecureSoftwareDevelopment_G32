from ..db import execute, fetch_all, fetch_one, get_db
from .modules import is_module_moderator


def get_comments(thread_id, viewer_id=None):
    rows = fetch_all(
        """
        SELECT c.comment_id AS id, c.thread_id, c.user_id, c.parent_comment_id AS reply_comment_id,
               c.comment_contents AS body, c.created_at, c.is_deleted,
               (SELECT COUNT(*) FROM comment_likes cl WHERE cl.comment_id = c.comment_id) AS likes_count,
               0 AS dislikes_count,
               u.user_name AS author,
               u.is_moderator, u.enrolled_program, u.cohort,
               CASE WHEN cl.user_id IS NOT NULL THEN 1 ELSE 0 END AS user_vote,
               CASE WHEN cr.report_id IS NOT NULL THEN 1 ELSE 0 END AS user_has_reported
        FROM comments c
        JOIN users u ON c.user_id = u.user_id
        LEFT JOIN comment_likes cl
          ON cl.comment_id = c.comment_id
         AND cl.user_id = %s
        LEFT JOIN comment_reports cr
          ON cr.comment_id = c.comment_id
         AND cr.user_id = %s
         AND cr.status = 'pending'
        WHERE c.thread_id = %s
        ORDER BY c.comment_id ASC
        """,
        (viewer_id or 0, viewer_id or 0, thread_id),
    )

    for row in rows:
        row["children"] = []
        if row["is_deleted"]:
            row["author"] = "[deleted]"
            row["body"] = "[this comment has been deleted]"
        row["author_initial"] = _initial(row["author"])
        row["comment_class"] = "comment comment-deleted" if row["is_deleted"] else "comment"
        row["avatar_class"] = "thread-avatar thread-avatar--deleted" if row["is_deleted"] else "thread-avatar"
        row["author_class"] = "comment-author comment-author--deleted" if row["is_deleted"] else "comment-author"
        row["body_class"] = "comment-body comment-body--deleted" if row["is_deleted"] else "comment-body"

    by_id = {int(row["id"]): row for row in rows}
    roots = []

    for row in rows:
        parent_id = int(row["reply_comment_id"] or 0)
        parent = by_id.get(parent_id)
        if parent is None:
            roots.append(row)
        else:
            parent["children"].append(row)

    return roots, len(rows)


def _initial(value):
    return (value or "U").strip()[:1].upper() or "U"


def create_comment(thread_id, user_id, body, reply_to_id=0):
    parent_id = reply_to_id or None
    return execute(
        """
        INSERT INTO comments (thread_id, user_id, comment_contents, parent_comment_id)
        VALUES (%s, %s, %s, %s)
        """,
        (thread_id, user_id, body, parent_id),
    )


def comment_belongs_to_thread(comment_id, thread_id):
    row = fetch_one(
        """
        SELECT 1
        FROM comments
        WHERE comment_id = %s AND thread_id = %s
        LIMIT 1
        """,
        (comment_id, thread_id),
    )
    return row is not None


def get_comment_context(comment_id):
    return fetch_one(
        """
        SELECT c.comment_id, c.thread_id, c.user_id, c.is_deleted, top.module_id
        FROM comments c
        JOIN threads th ON th.thread_id = c.thread_id
        JOIN topics top ON top.topic_id = th.topic_id
        WHERE c.comment_id = %s
        """,
        (comment_id,),
    )


def hide_comment(comment_id, moderator_id):
    context = get_comment_context(comment_id)
    if context is None:
        return "not_found"
    if not is_module_moderator(int(context["module_id"]), moderator_id):
        return "forbidden"

    execute(
        """
        UPDATE comments
        SET is_deleted = 1
        WHERE comment_id = %s
        """,
        (comment_id,),
    )
    execute(
        "DELETE FROM thread_best_answers WHERE comment_id = %s",
        (comment_id,),
    )
    return "hidden"


def update_comment(comment_id, user_id, body):
    context = get_comment_context(comment_id)
    if context is None:
        return "not_found"
    if int(context["user_id"]) != int(user_id) or int(context["is_deleted"]) == 1:
        return "forbidden"

    execute(
        "UPDATE comments SET comment_contents = %s WHERE comment_id = %s",
        (body, comment_id),
    )
    return "updated"


def delete_comment(comment_id, actor_id):
    context = get_comment_context(comment_id)
    if context is None:
        return "not_found"
    is_owner = int(context["user_id"]) == int(actor_id)
    is_moderator = is_module_moderator(int(context["module_id"]), actor_id)
    if not is_owner and not is_moderator:
        return "forbidden"

    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM comment_likes WHERE comment_id = %s",
                (comment_id,),
            )
            cursor.execute(
                "DELETE FROM thread_best_answers WHERE comment_id = %s",
                (comment_id,),
            )
            cursor.execute(
                """
                UPDATE comment_reports
                SET status = 'action_taken',
                    reviewed_by = %s,
                    reviewed_at = CURRENT_TIMESTAMP,
                    moderation_action = 'deleted'
                WHERE comment_id = %s
                  AND status = 'pending'
                """,
                (actor_id, comment_id),
            )
            cursor.execute(
                "UPDATE comments SET is_deleted = 1 WHERE comment_id = %s",
                (comment_id,),
            )
        db.commit()
        return "deleted"
    except Exception:
        db.rollback()
        raise
