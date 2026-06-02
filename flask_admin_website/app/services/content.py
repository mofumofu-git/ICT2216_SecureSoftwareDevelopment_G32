from ..db import execute, fetch_all, get_site_db


def get_threads():
    rows = fetch_all(
        get_site_db(),
        """
        SELECT t.thread_id, t.thread_name AS title, t.thread_contents AS body,
               t.created_at, u.user_name AS author,
               top.topic_name, m.module_name,
               (SELECT COUNT(*) FROM comments c WHERE c.thread_id = t.thread_id) AS reply_count
        FROM threads t
        JOIN users u ON t.user_id = u.user_id
        JOIN topics top ON t.topic_id = top.topic_id
        JOIN modules m ON top.module_id = m.module_id
        ORDER BY t.created_at DESC
        """,
    )
    for row in rows:
        row["module_topic_label"] = f"{row['module_name']} / {row['topic_name']}"
    return rows


def get_comments():
    rows = fetch_all(
        get_site_db(),
        """
        SELECT c.comment_id, c.comment_contents AS body, c.created_at, c.is_deleted,
               u.user_name AS author,
               t.thread_name AS thread_title, t.thread_id
        FROM comments c
        JOIN users u ON c.user_id = u.user_id
        JOIN threads t ON c.thread_id = t.thread_id
        ORDER BY c.created_at DESC
        """,
    )
    for row in rows:
        row["is_deleted"] = bool(row["is_deleted"])
        row["row_style"] = "opacity:0.6;" if row["is_deleted"] else ""
        row["preview"] = "[deleted]" if row["is_deleted"] else _truncate(row["body"] or "", 80)
        row["thread_title_preview"] = _truncate(row["thread_title"] or "", 40)
        row["status_label"] = "Deleted" if row["is_deleted"] else ""
    return rows


def _truncate(value, length):
    return value if len(value) <= length else value[:length].rstrip() + "..."


def delete_thread(thread_id):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT comment_id FROM comments WHERE thread_id = %s", (thread_id,))
            comment_ids = [int(row["comment_id"]) for row in cursor.fetchall()]
            if comment_ids:
                placeholders = ", ".join(["%s"] * len(comment_ids))
                cursor.execute(
                    f"DELETE FROM user_votes WHERE target_type = 'comment' AND target_id IN ({placeholders})",
                    tuple(comment_ids),
                )
                cursor.execute(
                    f"DELETE FROM reports WHERE target_type = 'comment' AND target_id IN ({placeholders})",
                    tuple(comment_ids),
                )
            cursor.execute("DELETE FROM user_votes WHERE target_type = 'thread' AND target_id = %s", (thread_id,))
            cursor.execute("DELETE FROM reports WHERE target_type = 'thread' AND target_id = %s", (thread_id,))
            cursor.execute("DELETE FROM comments WHERE thread_id = %s", (thread_id,))
            cursor.execute("DELETE FROM threads WHERE thread_id = %s", (thread_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise


def delete_comment(comment_id):
    return execute(
        get_site_db(),
        "UPDATE comments SET is_deleted = 1 WHERE comment_id = %s",
        (comment_id,),
    )
