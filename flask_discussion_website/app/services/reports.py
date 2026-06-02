from ..db import fetch_all, fetch_one, get_db


def submit_report(target_type, target_id, reporter_id, reason):
    if target_type not in {"thread", "comment"}:
        raise ValueError("Invalid report target.")

    target_table = "threads" if target_type == "thread" else "comments"
    target_pk = "thread_id" if target_type == "thread" else "comment_id"

    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                f"SELECT user_id FROM {target_table} WHERE {target_pk} = %s",
                (target_id,),
            )
            target = cursor.fetchone()
            if target is None:
                db.rollback()
                return "not_found"

            cursor.execute(
                """
                SELECT report_id
                FROM reports
                WHERE user_id = %s
                  AND target_type = %s
                  AND target_id = %s
                  AND is_resolved = 0
                LIMIT 1
                """,
                (reporter_id, target_type, target_id),
            )
            if cursor.fetchone() is not None:
                db.rollback()
                return "duplicate"

            cursor.execute(
                """
                INSERT INTO reports (user_id, target_type, target_id, reason)
                VALUES (%s, %s, %s, %s)
                """,
                (reporter_id, target_type, target_id, reason),
            )
            cursor.execute(
                f"UPDATE {target_table} SET is_reported = 1 WHERE {target_pk} = %s",
                (target_id,),
            )

        db.commit()
        return "created"
    except Exception:
        db.rollback()
        raise


def get_reports_for_moderator(moderator_id):
    rows = fetch_all(
        """
        SELECT r.report_id, r.target_type, r.target_id, r.reason, r.created_at,
               reporter.user_name AS reporter_name,
               m.module_id, m.module_name,
               top.topic_id, top.topic_name,
               COALESCE(th.thread_id, parent_th.thread_id) AS thread_id,
               CASE
                 WHEN r.target_type = 'thread' THEN th.thread_name
                 ELSE parent_th.thread_name
               END AS thread_title,
               CASE
                 WHEN r.target_type = 'thread' THEN th.thread_contents
                 ELSE c.comment_contents
               END AS content_preview,
               c.is_deleted AS comment_is_deleted,
               COALESCE(th.created_at, c.created_at) AS content_created_at
        FROM reports r
        JOIN users reporter ON reporter.user_id = r.user_id
        LEFT JOIN threads th
          ON r.target_type = 'thread'
         AND r.target_id = th.thread_id
        LEFT JOIN comments c
          ON r.target_type = 'comment'
         AND r.target_id = c.comment_id
        LEFT JOIN threads parent_th
          ON c.thread_id = parent_th.thread_id
        JOIN topics top
          ON top.topic_id = COALESCE(th.topic_id, parent_th.topic_id)
        JOIN modules m
          ON m.module_id = top.module_id
        JOIN module_moderator mm
          ON mm.module_id = m.module_id
         AND mm.user_id = %s
        WHERE r.is_resolved = 0
        ORDER BY m.module_name ASC, top.topic_name ASC, r.created_at DESC
        """,
        (moderator_id,),
    )
    return [_prepare_moderator_report(row) for row in rows]


def get_report_groups_for_moderator(moderator_id):
    reports = get_reports_for_moderator(moderator_id)
    modules = []
    module_lookup = {}

    for report in reports:
        module = module_lookup.get(report["module_id"])
        if module is None:
            module = {
                "id": report["module_id"],
                "name": report["module_name"],
                "topics": [],
                "_topic_lookup": {},
            }
            module_lookup[report["module_id"]] = module
            modules.append(module)

        topic = module["_topic_lookup"].get(report["topic_id"])
        if topic is None:
            topic = {
                "id": report["topic_id"],
                "name": report["topic_name"],
                "reports": [],
            }
            module["_topic_lookup"][report["topic_id"]] = topic
            module["topics"].append(topic)

        topic["reports"].append(report)

    for module in modules:
        module.pop("_topic_lookup", None)

    return modules


def _prepare_moderator_report(report):
    is_thread = report["target_type"] == "thread"
    is_deleted_comment = bool(report["comment_is_deleted"])
    report["is_thread"] = is_thread
    report["is_comment"] = not is_thread
    report["target_label"] = "Thread" if is_thread else "Comment"
    report["can_hide_comment"] = (not is_thread) and (not is_deleted_comment)
    report["content_text"] = "[deleted]" if is_deleted_comment else _truncate(report["content_preview"] or "[content unavailable]", 220)
    return report


def _truncate(value, length):
    return value if len(value) <= length else value[:length].rstrip() + "..."


def get_report_target_for_moderator(report_id, moderator_id):
    return fetch_one(
        """
        SELECT r.report_id, r.target_type, r.target_id,
               m.module_id,
               COALESCE(th.thread_id, parent_th.thread_id) AS thread_id
        FROM reports r
        LEFT JOIN threads th
          ON r.target_type = 'thread'
         AND r.target_id = th.thread_id
        LEFT JOIN comments c
          ON r.target_type = 'comment'
         AND r.target_id = c.comment_id
        LEFT JOIN threads parent_th
          ON c.thread_id = parent_th.thread_id
        JOIN topics top
          ON top.topic_id = COALESCE(th.topic_id, parent_th.topic_id)
        JOIN modules m
          ON m.module_id = top.module_id
        JOIN module_moderator mm
          ON mm.module_id = m.module_id
         AND mm.user_id = %s
        WHERE r.report_id = %s
          AND r.is_resolved = 0
        LIMIT 1
        """,
        (moderator_id, report_id),
    )


def hide_reported_comment(report_id, moderator_id):
    report = get_report_target_for_moderator(report_id, moderator_id)
    if report is None:
        return "not_found"
    if report["target_type"] != "comment":
        return "invalid_target"

    comment_id = int(report["target_id"])
    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                """
                UPDATE comments
                SET is_deleted = 1, is_reported = 0
                WHERE comment_id = %s
                """,
                (comment_id,),
            )
            cursor.execute(
                """
                UPDATE reports
                SET is_resolved = 1
                WHERE target_type = 'comment'
                  AND target_id = %s
                  AND is_resolved = 0
                """,
                (comment_id,),
            )
        db.commit()
        return "hidden"
    except Exception:
        db.rollback()
        raise


def delete_reported_comment(report_id, moderator_id):
    report = get_report_target_for_moderator(report_id, moderator_id)
    if report is None:
        return "not_found"
    if report["target_type"] != "comment":
        return "invalid_target"

    comment_id = int(report["target_id"])
    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM user_votes WHERE target_type = 'comment' AND target_id = %s",
                (comment_id,),
            )
            cursor.execute(
                "DELETE FROM reports WHERE target_type = 'comment' AND target_id = %s",
                (comment_id,),
            )
            cursor.execute(
                "DELETE FROM comments WHERE comment_id = %s",
                (comment_id,),
            )
        db.commit()
        return "deleted"
    except Exception:
        db.rollback()
        raise


def delete_reported_thread(report_id, moderator_id):
    report = get_report_target_for_moderator(report_id, moderator_id)
    if report is None:
        return "not_found"
    if report["target_type"] != "thread":
        return "invalid_target"

    thread_id = int(report["target_id"])
    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "SELECT comment_id FROM comments WHERE thread_id = %s",
                (thread_id,),
            )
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

            cursor.execute(
                "DELETE FROM user_votes WHERE target_type = 'thread' AND target_id = %s",
                (thread_id,),
            )
            cursor.execute(
                "DELETE FROM reports WHERE target_type = 'thread' AND target_id = %s",
                (thread_id,),
            )
            cursor.execute(
                "DELETE FROM comments WHERE thread_id = %s",
                (thread_id,),
            )
            cursor.execute(
                "DELETE FROM threads WHERE thread_id = %s",
                (thread_id,),
            )
        db.commit()
        return "deleted"
    except Exception:
        db.rollback()
        raise
