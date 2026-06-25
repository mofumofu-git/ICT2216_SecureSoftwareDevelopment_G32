from ..db import db_helper
from ..models import Report
from .comment_repository import CommentRepository


class ReportRepository:
    def __init__(self, comment_repository=None):
        self.comment_repository = comment_repository or CommentRepository()

    def target_exists(self, target_type, target_id):
        if target_type not in {"thread", "comment"}:
            raise ValueError("Invalid report target.")
        target_table = "threads" if target_type == "thread" else "comments"
        target_pk = "thread_id" if target_type == "thread" else "comment_id"
        row = db_helper.fetch_one(
            f"SELECT 1 FROM {target_table} WHERE {target_pk} = %s LIMIT 1",
            (target_id,),
        )
        return row is not None

    def find_target_context(self, target_type, target_id):
        if target_type == "thread":
            return db_helper.fetch_one(
                """
                SELECT th.thread_id AS target_id, top.module_id
                FROM threads th
                JOIN topics top ON top.topic_id = th.topic_id
                WHERE th.thread_id = %s
                  AND th.is_deleted = 0
                LIMIT 1
                """,
                (target_id,),
            )
        if target_type == "comment":
            return db_helper.fetch_one(
                """
                SELECT c.comment_id AS target_id, top.module_id
                FROM comments c
                JOIN threads th ON th.thread_id = c.thread_id
                JOIN topics top ON top.topic_id = th.topic_id
                WHERE c.comment_id = %s
                  AND th.is_deleted = 0
                  AND c.is_deleted = 0
                LIMIT 1
                """,
                (target_id,),
            )
        return None

    def pending_report_exists(self, target_type, target_id, reporter_id):
        if target_type not in {"thread", "comment"}:
            raise ValueError("Invalid report target.")
        target_pk = "thread_id" if target_type == "thread" else "comment_id"
        report_table = "thread_reports" if target_type == "thread" else "comment_reports"
        row = db_helper.fetch_one(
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
        return row is not None

    def insert_report(self, target_type, target_id, reporter_id, reason):
        if target_type not in {"thread", "comment"}:
            raise ValueError("Invalid report target.")
        target_pk = "thread_id" if target_type == "thread" else "comment_id"
        report_table = "thread_reports" if target_type == "thread" else "comment_reports"
        return db_helper.execute(
            f"""
            INSERT INTO {report_table} (user_id, {target_pk}, reason)
            VALUES (%s, %s, %s)
            """,
            (reporter_id, target_id, reason),
        )

    def find_pending_for_moderator(self, moderator_id):
        rows = db_helper.fetch_all(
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
            JOIN topics top ON top.topic_id = th.topic_id
            JOIN modules m ON m.module_id = top.module_id
            JOIN module_moderator mm ON mm.module_id = m.module_id AND mm.user_id = %s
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
            JOIN module_moderator mm ON mm.module_id = m.module_id AND mm.user_id = %s
            WHERE r.status = 'pending'
              AND th.is_deleted = 0
            ORDER BY module_name ASC, topic_name ASC, created_at DESC
            """,
            (moderator_id, moderator_id),
        )
        return [Report.from_row(row) for row in rows]

    def find_target_for_moderator(self, report_id, moderator_id, target_type=None):
        if target_type == "thread":
            return self._find_thread_target(report_id, moderator_id)
        if target_type == "comment":
            return self._find_comment_target(report_id, moderator_id)
        thread_report = self._find_thread_target(report_id, moderator_id)
        if thread_report is not None:
            return thread_report
        return self._find_comment_target(report_id, moderator_id)

    def hide_reported_comment(self, comment_id, moderator_id):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute("DELETE FROM thread_best_answers WHERE comment_id = %s", (comment_id,))
                cursor.execute("UPDATE comments SET is_deleted = 1 WHERE comment_id = %s", (comment_id,))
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
        except Exception:
            db.rollback()
            raise

    def delete_reported_comment(self, comment_id, moderator_id):
        self.comment_repository.delete_with_reports(comment_id, moderator_id)

    def delete_reported_thread(self, thread_id, moderator_id):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute("DELETE FROM thread_best_answers WHERE thread_id = %s", (thread_id,))
                cursor.execute("DELETE FROM thread_likes WHERE thread_id = %s", (thread_id,))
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
                cursor.execute("UPDATE comments SET is_deleted = 1 WHERE thread_id = %s", (thread_id,))
                cursor.execute("UPDATE threads SET is_deleted = 1 WHERE thread_id = %s", (thread_id,))
            db.commit()
        except Exception:
            db.rollback()
            raise

    def mark_report_dismissed(self, report: Report, moderator_id):
        report_table = "thread_reports" if report["target_type"] == "thread" else "comment_reports"
        return db_helper.execute(
            f"""
            UPDATE {report_table}
            SET status = 'dismissed',
                reviewed_by = %s,
                reviewed_at = CURRENT_TIMESTAMP,
                moderation_action = 'none'
            WHERE report_id = %s
              AND status = 'pending'
            """,
            (moderator_id, report["report_id"]),
        )

    def _find_thread_target(self, report_id, moderator_id):
        row = db_helper.fetch_one(
            """
            SELECT r.report_id, 'thread' AS target_type, r.thread_id AS target_id,
                   m.module_id,
                   th.thread_id
            FROM thread_reports r
            JOIN threads th ON th.thread_id = r.thread_id
            JOIN topics top ON top.topic_id = th.topic_id
            JOIN modules m ON m.module_id = top.module_id
            JOIN module_moderator mm ON mm.module_id = m.module_id AND mm.user_id = %s
            WHERE r.report_id = %s
              AND r.status = 'pending'
            LIMIT 1
            """,
            (moderator_id, report_id),
        )
        return Report.from_row(row)

    def _find_comment_target(self, report_id, moderator_id):
        row = db_helper.fetch_one(
            """
            SELECT r.report_id, 'comment' AS target_type, r.comment_id AS target_id,
                   m.module_id,
                   th.thread_id
            FROM comment_reports r
            JOIN comments c ON c.comment_id = r.comment_id
            JOIN threads th ON th.thread_id = c.thread_id
            JOIN topics top ON top.topic_id = th.topic_id
            JOIN modules m ON m.module_id = top.module_id
            JOIN module_moderator mm ON mm.module_id = m.module_id AND mm.user_id = %s
            WHERE r.report_id = %s
              AND r.status = 'pending'
            LIMIT 1
            """,
            (moderator_id, report_id),
        )
        return Report.from_row(row)
