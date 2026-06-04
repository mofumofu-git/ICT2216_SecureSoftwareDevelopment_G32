from ..db import execute, fetch_all, fetch_one, get_db
from .modules import is_module_moderator


def create_thread(topic_id, user_id, title, body):
    return execute(
        """
        INSERT INTO threads (topic_id, user_id, thread_name, thread_contents)
        VALUES (%s, %s, %s, %s)
        """,
        (topic_id, user_id, title, body),
    )


def get_threads(topic_id=None, search=None, filter_by="all", sort_by="newest", user_id=None):
    sql = """
        SELECT t.thread_id AS id, t.thread_name AS title, t.thread_contents AS body,
               t.topic_id, t.user_id AS author_id, u.user_name AS author,
               t.created_at, top.topic_name, m.module_id,
               CONCAT(m.module_code, ' ', m.module_name) AS module_name,
               (SELECT COUNT(*) FROM thread_likes tl WHERE tl.thread_id = t.thread_id) AS likes_count,
               0 AS dislikes_count,
               CASE WHEN EXISTS (
                   SELECT 1 FROM thread_reports tr
                   WHERE tr.thread_id = t.thread_id AND tr.status = 'pending'
               ) THEN 1 ELSE 0 END AS is_reported,
               u.is_moderator AS author_is_moderator,
               u.enrolled_program AS author_program,
               u.cohort AS author_cohort,
               (SELECT COUNT(*) FROM comments c WHERE c.thread_id = t.thread_id AND c.is_deleted = 0) AS reply_count
        FROM threads t
        JOIN users u ON t.user_id = u.user_id
        JOIN topics top ON t.topic_id = top.topic_id
        JOIN modules m ON top.module_id = m.module_id
        WHERE t.is_deleted = 0
    """
    params = []

    if topic_id is not None:
        sql += " AND t.topic_id = %s"
        params.append(topic_id)

    if search:
        sql += " AND (t.thread_name LIKE %s OR t.thread_contents LIKE %s)"
        like = f"%{search}%"
        params.extend([like, like])

    if filter_by == "mine" and user_id is not None:
        sql += " AND t.user_id = %s"
        params.append(user_id)
    elif filter_by == "unanswered":
        sql += " AND NOT EXISTS (SELECT 1 FROM comments c WHERE c.thread_id = t.thread_id AND c.is_deleted = 0)"
    elif filter_by == "answered":
        sql += " AND EXISTS (SELECT 1 FROM comments c WHERE c.thread_id = t.thread_id AND c.is_deleted = 0)"

    sort_options = {
        "newest": "t.created_at DESC, t.thread_id DESC",
        "oldest": "t.created_at ASC, t.thread_id ASC",
        "most_liked": "likes_count DESC, t.created_at DESC, t.thread_id DESC",
        "most_replies": "reply_count DESC, t.created_at DESC, t.thread_id DESC",
    }
    sql += f" ORDER BY {sort_options.get(sort_by, sort_options['newest'])}"
    rows = fetch_all(sql, tuple(params))
    for row in rows:
        row["body_preview"] = _truncate(row["body"] or "", 160)
        row["author_initial"] = _initial(row["author"])
    return rows


def _truncate(value, length):
    return value if len(value) <= length else value[:length].rstrip() + "..."


def _initial(value):
    return (value or "U").strip()[:1].upper() or "U"


def get_thread(thread_id, viewer_id=None):
    thread = fetch_one(
        """
        SELECT t.thread_id AS id, t.thread_name AS title, t.thread_contents AS body,
               t.topic_id, t.user_id AS author_id, u.user_name AS author,
               t.created_at, top.topic_name, m.module_id,
               CONCAT(m.module_code, ' ', m.module_name) AS module_name,
               (SELECT COUNT(*) FROM thread_likes tl WHERE tl.thread_id = t.thread_id) AS likes_count,
               0 AS dislikes_count,
               CASE WHEN EXISTS (
                   SELECT 1 FROM thread_reports tr
                   WHERE tr.thread_id = t.thread_id AND tr.status = 'pending'
               ) THEN 1 ELSE 0 END AS is_reported,
               u.is_moderator AS author_is_moderator,
               u.enrolled_program AS author_program,
               u.cohort AS author_cohort,
               CASE WHEN tl.user_id IS NOT NULL THEN 1 ELSE 0 END AS user_vote,
               CASE WHEN tr.report_id IS NOT NULL THEN 1 ELSE 0 END AS user_has_reported
        FROM threads t
        JOIN users u ON t.user_id = u.user_id
        JOIN topics top ON t.topic_id = top.topic_id
        JOIN modules m ON top.module_id = m.module_id
        LEFT JOIN thread_likes tl
          ON tl.thread_id = t.thread_id
         AND tl.user_id = %s
        LEFT JOIN thread_reports tr
          ON tr.thread_id = t.thread_id
         AND tr.user_id = %s
         AND tr.status = 'pending'
        WHERE t.thread_id = %s
          AND t.is_deleted = 0
        """,
        (viewer_id or 0, viewer_id or 0, thread_id),
    )
    if thread is not None:
        thread["author_initial"] = _initial(thread["author"])
    return thread


def update_thread(thread_id, user_id, title, body):
    thread = get_thread(thread_id)
    if thread is None:
        return "not_found"
    if int(thread["author_id"]) != int(user_id):
        return "forbidden"

    execute(
        """
        UPDATE threads
        SET thread_name = %s, thread_contents = %s
        WHERE thread_id = %s
        """,
        (title, body, thread_id),
    )
    return "updated"


def delete_thread(thread_id, actor_id):
    thread = get_thread(thread_id)
    if thread is None:
        return "not_found"
    is_owner = int(thread["author_id"]) == int(actor_id)
    is_moderator = is_module_moderator(int(thread["module_id"]), actor_id)
    if not is_owner and not is_moderator:
        return "forbidden"

    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM thread_best_answers WHERE thread_id = %s",
                (thread_id,),
            )
            cursor.execute(
                "UPDATE threads SET is_deleted = 1 WHERE thread_id = %s",
                (thread_id,),
            )
            cursor.execute(
                """
                UPDATE thread_reports
                SET status = 'action_taken',
                    reviewed_by = %s,
                    reviewed_at = CURRENT_TIMESTAMP,
                    moderation_action = 'deleted'
                WHERE thread_id = %s
                  AND status = 'pending'
                """,
                (actor_id, thread_id),
            )
            cursor.execute(
                """
                UPDATE comment_reports cr
                JOIN comments c ON c.comment_id = cr.comment_id
                SET cr.status = 'action_taken',
                    cr.reviewed_by = %s,
                    cr.reviewed_at = CURRENT_TIMESTAMP,
                    cr.moderation_action = 'deleted'
                WHERE c.thread_id = %s
                  AND cr.status = 'pending'
                """,
                (actor_id, thread_id),
            )
            cursor.execute(
                "UPDATE comments SET is_deleted = 1 WHERE thread_id = %s",
                (thread_id,),
            )
        db.commit()
        return "deleted"
    except Exception:
        db.rollback()
        raise
