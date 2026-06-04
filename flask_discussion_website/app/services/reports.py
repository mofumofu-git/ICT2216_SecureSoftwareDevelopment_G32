from ..db import fetch_all, fetch_one, get_db


def submit_report(target_type, target_id, reporter_id, reason):
    if target_type not in {"thread", "comment"}:
        raise ValueError("Invalid report target.")

    target_table = "threads" if target_type == "thread" else "comments"
    target_pk = "thread_id" if target_type == "thread" else "comment_id"
    report_table = "thread_reports" if target_type == "thread" else "comment_reports"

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
                f"""
                SELECT report_id
                FROM {report_table}
                WHERE user_id = %s
                  AND {target_pk} = %s
                  AND status = 'pending'
                LIMIT 1
                """,
                (reporter_id, target_id),
            )
            if cursor.fetchone() is not None:
                db.rollback()
                return "duplicate"

            cursor.execute(
                f"""
                INSERT INTO {report_table} (user_id, {target_pk}, reason)
                VALUES (%s, %s, %s)
                """,
                (reporter_id, target_id, reason),
            )

        db.commit()
        return "created"
    except Exception:
        db.rollback()
        raise


def get_reports_for_moderator(moderator_id):
    rows = fetch_all(
        """
        SELECT r.report_id, 'thread' AS target_type, r.thread_id AS target_id, r.reason, r.created_at,
               reporter.user_name AS reporter_name,
               m.module_id, m.module_name,
               top.topic_id, top.topic_name,
               th.thread_id,
               th.thread_name AS thread_title,
               th.thread_contents AS content_preview,
               0 AS comment_is_deleted,
               th.created_at AS content_created_at
        FROM thread_reports r
        JOIN users reporter ON reporter.user_id = r.user_id
        JOIN threads th ON th.thread_id = r.thread_id
        JOIN topics top
          ON top.topic_id = th.topic_id
        JOIN modules m
          ON m.module_id = top.module_id
        JOIN module_moderator mm
          ON mm.module_id = m.module_id
         AND mm.user_id = %s
        WHERE r.status = 'pending'
          AND th.is_deleted = 0
        UNION ALL
        SELECT r.report_id, 'comment' AS target_type, r.comment_id AS target_id, r.reason, r.created_at,
               reporter.user_name AS reporter_name,
               m.module_id, m.module_name,
               top.topic_id, top.topic_name,
               th.thread_id,
               th.thread_name AS thread_title,
               c.comment_contents AS content_preview,
               c.is_deleted AS comment_is_deleted,
               c.created_at AS content_created_at
        FROM comment_reports r
        JOIN users reporter ON reporter.user_id = r.user_id
        JOIN comments c ON c.comment_id = r.comment_id
        JOIN threads th ON th.thread_id = c.thread_id
        JOIN topics top ON top.topic_id = th.topic_id
        JOIN modules m ON m.module_id = top.module_id
        JOIN module_moderator mm
          ON mm.module_id = m.module_id
         AND mm.user_id = %s
        WHERE r.status = 'pending'
          AND th.is_deleted = 0
        ORDER BY module_name ASC, topic_name ASC, created_at DESC
        """,
        (moderator_id, moderator_id),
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


def get_report_target_for_moderator(report_id, moderator_id, target_type=None):
    if target_type == "thread":
        return _get_thread_report_target(report_id, moderator_id)
    if target_type == "comment":
        return _get_comment_report_target(report_id, moderator_id)

    thread_report = _get_thread_report_target(report_id, moderator_id)
    if thread_report is not None:
        return thread_report
    return _get_comment_report_target(report_id, moderator_id)


def _get_thread_report_target(report_id, moderator_id):
    return fetch_one(
        """
        SELECT r.report_id, 'thread' AS target_type, r.thread_id AS target_id,
               m.module_id,
               th.thread_id
        FROM thread_reports r
        JOIN threads th ON th.thread_id = r.thread_id
        JOIN topics top
          ON top.topic_id = th.topic_id
        JOIN modules m
          ON m.module_id = top.module_id
        JOIN module_moderator mm
          ON mm.module_id = m.module_id
         AND mm.user_id = %s
        WHERE r.report_id = %s
          AND r.status = 'pending'
        LIMIT 1
        """,
        (moderator_id, report_id),
    )


def _get_comment_report_target(report_id, moderator_id):
    return fetch_one(
        """
        SELECT r.report_id, 'comment' AS target_type, r.comment_id AS target_id,
               m.module_id,
               th.thread_id
        FROM comment_reports r
        JOIN comments c ON c.comment_id = r.comment_id
        JOIN threads th ON th.thread_id = c.thread_id
        JOIN topics top ON top.topic_id = th.topic_id
        JOIN modules m ON m.module_id = top.module_id
        JOIN module_moderator mm
          ON mm.module_id = m.module_id
         AND mm.user_id = %s
        WHERE r.report_id = %s
          AND r.status = 'pending'
        LIMIT 1
        """,
        (moderator_id, report_id),
    )


def hide_reported_comment(report_id, moderator_id):
    report = get_report_target_for_moderator(report_id, moderator_id, "comment")
    if report is None:
        return "not_found"
    if report["target_type"] != "comment":
        return "invalid_target"

    comment_id = int(report["target_id"])
    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM thread_best_answers WHERE comment_id = %s",
                (comment_id,),
            )
            cursor.execute(
                """
                UPDATE comments
                SET is_deleted = 1
                WHERE comment_id = %s
                """,
                (comment_id,),
            )
            cursor.execute(
                """
                UPDATE comment_reports
                SET status = 'action_taken',
                    reviewed_by = %s,
                    reviewed_at = CURRENT_TIMESTAMP,
                    moderation_action = 'hidden'
                WHERE comment_id = %s
                  AND status = 'pending'
                """,
                (moderator_id, comment_id),
            )
        db.commit()
        return "hidden"
    except Exception:
        db.rollback()
        raise


def delete_reported_comment(report_id, moderator_id):
    report = get_report_target_for_moderator(report_id, moderator_id, "comment")
    if report is None:
        return "not_found"
    if report["target_type"] != "comment":
        return "invalid_target"

    comment_id = int(report["target_id"])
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
                (moderator_id, comment_id),
            )
            cursor.execute("UPDATE comments SET is_deleted = 1 WHERE comment_id = %s", (comment_id,))
        db.commit()
        return "deleted"
    except Exception:
        db.rollback()
        raise


def delete_reported_thread(report_id, moderator_id):
    report = get_report_target_for_moderator(report_id, moderator_id, "thread")
    if report is None:
        return "not_found"
    if report["target_type"] != "thread":
        return "invalid_target"

    thread_id = int(report["target_id"])
    db = get_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM thread_best_answers WHERE thread_id = %s",
                (thread_id,),
            )
            cursor.execute(
                "DELETE FROM thread_likes WHERE thread_id = %s",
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
                (moderator_id, thread_id),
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
                (moderator_id, thread_id),
            )
            cursor.execute(
                "UPDATE comments SET is_deleted = 1 WHERE thread_id = %s",
                (thread_id,),
            )
            cursor.execute(
                "UPDATE threads SET is_deleted = 1 WHERE thread_id = %s",
                (thread_id,),
            )
        db.commit()
        return "deleted"
    except Exception:
        db.rollback()
        raise
