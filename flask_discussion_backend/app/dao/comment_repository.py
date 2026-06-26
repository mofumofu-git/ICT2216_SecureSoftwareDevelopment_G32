from ..db import db_helper
from ..models import BestAnswer, Comment, CommentContext


class CommentRepository:
    def find_by_thread(self, thread_id, viewer_id=None):
        rows = db_helper.fetch_all(
            """
            SELECT c.comment_id AS id, c.thread_id, c.user_id, c.parent_comment_id AS reply_comment_id,
                   c.comment_contents AS body, c.created_at, c.is_deleted,
                   (SELECT COUNT(*) FROM comment_likes cl WHERE cl.comment_id = c.comment_id) AS likes_count,
                   CASE WHEN tba.comment_id IS NOT NULL THEN 1 ELSE 0 END AS is_best_answer,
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
            LEFT JOIN thread_best_answers tba
              ON tba.thread_id = c.thread_id
             AND tba.comment_id = c.comment_id
            WHERE c.thread_id = %s
            ORDER BY c.comment_id ASC
            """,
            (viewer_id or 0, viewer_id or 0, thread_id),
        )
        return [Comment.from_row(row) for row in rows]

    def insert(self, comment: Comment):
        return db_helper.execute(
            """
            INSERT INTO comments (thread_id, user_id, comment_contents, parent_comment_id)
            VALUES (%s, %s, %s, %s)
            """,
            (comment.thread_id, comment.user_id, comment.body, comment.reply_comment_id),
        )

    def belongs_to_thread(self, comment_id, thread_id):
        row = db_helper.fetch_one(
            """
            SELECT 1
            FROM comments
            WHERE comment_id = %s
              AND thread_id = %s
              AND is_deleted = 0
            LIMIT 1
            """,
            (comment_id, thread_id),
        )
        return row is not None

    def find_context(self, comment_id):
        row = db_helper.fetch_one(
            """
            SELECT c.comment_id, c.thread_id, c.user_id, c.is_deleted, top.module_id
            FROM comments c
            JOIN threads th ON th.thread_id = c.thread_id
            JOIN topics top ON top.topic_id = th.topic_id
            WHERE c.comment_id = %s
            """,
            (comment_id,),
        )
        return CommentContext.from_row(row)

    def find_best_answer_for_thread(self, thread_id):
        row = db_helper.fetch_one(
            """
            SELECT tba.thread_id, tba.comment_id, c.user_id AS comment_author_id
            FROM thread_best_answers tba
            JOIN comments c ON c.comment_id = tba.comment_id
            WHERE tba.thread_id = %s
            """,
            (thread_id,),
        )
        return BestAnswer.from_row(row)

    def select_best_answer(self, thread_id, comment_id, selected_by_user_id, new_author_id):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO thread_best_answers (thread_id, comment_id, selected_by_user_id)
                    VALUES (%s, %s, %s)
                    """,
                    (thread_id, comment_id, selected_by_user_id),
                )
                if new_author_id:
                    cursor.execute(
                        "UPDATE users SET points_count = points_count + 50 WHERE user_id = %s",
                        (new_author_id,),
                    )
            db.commit()
        except Exception:
            db.rollback()
            raise

    def hide(self, comment_id):
        db_helper.execute(
            """
            UPDATE comments
            SET is_deleted = 1
            WHERE comment_id = %s
            """,
            (comment_id,),
        )
        db_helper.execute("DELETE FROM thread_best_answers WHERE comment_id = %s", (comment_id,))

    def update(self, comment: Comment):
        return db_helper.execute(
            "UPDATE comments SET comment_contents = %s WHERE comment_id = %s",
            (comment.body, comment.id),
        )

    def delete_with_reports(self, comment_id, actor_id):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                comment_ids = self._find_comment_subtree_ids(cursor, comment_id)
                if not comment_ids:
                    return
                placeholders = ", ".join(["%s"] * len(comment_ids))
                params = tuple(comment_ids)

                cursor.execute(f"DELETE FROM comment_likes WHERE comment_id IN ({placeholders})", params)
                cursor.execute(f"DELETE FROM thread_best_answers WHERE comment_id IN ({placeholders})", params)
                cursor.execute(
                    f"""
                    UPDATE comment_reports
                    SET status = 'action_taken',
                        reviewed_by = %s,
                        reviewed_at = CURRENT_TIMESTAMP,
                        moderation_action = 'deleted'
                    WHERE comment_id IN ({placeholders})
                      AND status = 'pending'
                    """,
                    (actor_id, *params),
                )
                cursor.execute(f"DELETE FROM comment_reports WHERE comment_id IN ({placeholders})", params)
                self._delete_comments_leaf_first(cursor, comment_ids)
            db.commit()
        except Exception:
            db.rollback()
            raise

    def _find_comment_subtree_ids(self, cursor, root_comment_id):
        pending = [root_comment_id]
        ordered_ids = []
        while pending:
            current_id = pending.pop()
            ordered_ids.append(current_id)
            cursor.execute(
                "SELECT comment_id FROM comments WHERE parent_comment_id = %s",
                (current_id,),
            )
            pending.extend(int(row["comment_id"]) for row in cursor.fetchall())
        return ordered_ids

    def _delete_comments_leaf_first(self, cursor, comment_ids):
        for comment_id in reversed(comment_ids):
            cursor.execute("DELETE FROM comments WHERE comment_id = %s", (comment_id,))
