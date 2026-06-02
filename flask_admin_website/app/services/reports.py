from ..db import execute, fetch_all, fetch_one, get_site_db


def count_open_reports():
    row = fetch_one(
        get_site_db(),
        "SELECT COUNT(*) AS cnt FROM reports WHERE is_resolved = 0",
    )
    return int(row["cnt"] if row else 0)


def get_report(report_id):
    return fetch_one(
        get_site_db(),
        "SELECT * FROM reports WHERE report_id = %s",
        (report_id,),
    )


def get_reports():
    rows = fetch_all(
        get_site_db(),
        """
        SELECT r.report_id, r.target_type, r.target_id, r.reason,
               r.created_at, r.is_resolved,
               u.user_name AS reporter_name,
               t.thread_name AS thread_title,
               t.thread_id AS thread_link_id,
               c.comment_contents AS comment_body,
               c.is_deleted AS comment_is_deleted,
               ct.thread_id AS comment_thread_id
        FROM reports r
        JOIN users u ON r.user_id = u.user_id
        LEFT JOIN threads t ON r.target_type = 'thread' AND r.target_id = t.thread_id
        LEFT JOIN comments c ON r.target_type = 'comment' AND r.target_id = c.comment_id
        LEFT JOIN threads ct ON r.target_type = 'comment' AND c.thread_id = ct.thread_id
        ORDER BY r.is_resolved ASC, r.created_at DESC
        """,
    )
    return [_prepare_report(row) for row in rows]


def _prepare_report(report):
    is_thread = report["target_type"] == "thread"
    is_resolved = bool(report["is_resolved"])

    if is_thread:
        preview = report["thread_title"] or "(deleted)"
        link_id = int(report["thread_link_id"] or 0)
    else:
        if report["comment_is_deleted"]:
            preview = "[deleted]"
        else:
            preview = _truncate(report["comment_body"] or "", 80)
        link_id = int(report["comment_thread_id"] or 0)

    report["is_thread"] = is_thread
    report["is_resolved"] = is_resolved
    report["type_label"] = "Thread" if is_thread else "Comment"
    report["preview"] = preview
    report["link_id"] = link_id
    report["delete_action"] = "delete_thread" if is_thread else "delete_comment"
    report["delete_label"] = f"Delete {report['type_label']}"
    report["delete_target_label"] = report["type_label"].lower()
    report["row_style"] = "opacity:0.55;" if is_resolved else ""
    return report


def _truncate(value, length):
    return value if len(value) <= length else value[:length].rstrip() + "..."


def dismiss_report(report):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute("UPDATE reports SET is_resolved = 1 WHERE report_id = %s", (report["report_id"],))
            cursor.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM reports
                WHERE target_type = %s AND target_id = %s AND is_resolved = 0
                """,
                (report["target_type"], report["target_id"]),
            )
            remaining = cursor.fetchone()
            if int(remaining["cnt"]) == 0:
                table = "threads" if report["target_type"] == "thread" else "comments"
                pk = "thread_id" if report["target_type"] == "thread" else "comment_id"
                cursor.execute(
                    f"UPDATE {table} SET is_reported = 0 WHERE {pk} = %s",
                    (report["target_id"],),
                )
        db.commit()
    except Exception:
        db.rollback()
        raise


def delete_reported_thread(report):
    thread_id = int(report["target_id"])
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "UPDATE reports SET is_resolved = 1 WHERE target_type = 'thread' AND target_id = %s",
                (thread_id,),
            )
            cursor.execute(
                """
                UPDATE reports SET is_resolved = 1
                WHERE target_type = 'comment'
                  AND target_id IN (SELECT comment_id FROM comments WHERE thread_id = %s)
                """,
                (thread_id,),
            )
            cursor.execute("DELETE FROM user_votes WHERE target_type = 'thread' AND target_id = %s", (thread_id,))
            cursor.execute("DELETE FROM comments WHERE thread_id = %s", (thread_id,))
            cursor.execute("DELETE FROM threads WHERE thread_id = %s", (thread_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise


def delete_reported_comment(report):
    comment_id = int(report["target_id"])
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "UPDATE reports SET is_resolved = 1 WHERE target_type = 'comment' AND target_id = %s",
                (comment_id,),
            )
            cursor.execute(
                "UPDATE comments SET is_deleted = 1, is_reported = 0 WHERE comment_id = %s",
                (comment_id,),
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
