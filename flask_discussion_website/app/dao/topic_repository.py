from ..db import db_helper
from ..security_utils.validation import sql_like_contains
from ..models import Topic


class TopicRepository:
    def find_many(self, module_id, search=None):
        sql = """
            SELECT t.topic_id AS id, t.topic_name AS name, t.created_at,
                   t.user_id, u.user_name AS author,
                   COUNT(DISTINCT th.thread_id) AS thread_count,
                   COUNT(DISTINCT c.comment_id) AS reply_count
            FROM topics t
            JOIN users u ON u.user_id = t.user_id
            LEFT JOIN threads th ON th.topic_id = t.topic_id AND th.is_deleted = 0
            LEFT JOIN comments c ON c.thread_id = th.thread_id
            WHERE t.module_id = %s
        """
        params = [module_id]
        if search:
            sql += " AND t.topic_name LIKE %s ESCAPE '\\\\'"
            params.append(sql_like_contains(search))
        sql += """
            GROUP BY t.topic_id, t.topic_name, t.created_at, t.user_id, u.user_name
            ORDER BY t.topic_name
        """
        rows = db_helper.fetch_all(sql, tuple(params))
        return [Topic.from_row(row) for row in rows]

    def insert(self, topic: Topic):
        return db_helper.execute(
            """
            INSERT INTO topics (module_id, user_id, topic_name)
            VALUES (%s, %s, %s)
            """,
            (topic.module_id, topic.user_id, topic.name),
        )

    def find_by_id(self, topic_id):
        row = db_helper.fetch_one(
            """
            SELECT t.topic_id AS id, t.topic_name AS name, t.module_id,
                   t.user_id, CONCAT(m.module_code, ' ', m.module_name) AS module_name,
                   t.created_at, u.user_name AS author
            FROM topics t
            JOIN modules m ON m.module_id = t.module_id
            JOIN users u ON u.user_id = t.user_id
            WHERE t.topic_id = %s
            """,
            (topic_id,),
        )
        return Topic.from_row(row)

    def update(self, topic: Topic):
        return db_helper.execute(
            "UPDATE topics SET topic_name = %s WHERE topic_id = %s",
            (topic.name, topic.id),
        )

    def delete_graph(self, topic_id):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute("SELECT thread_id FROM threads WHERE topic_id = %s", (topic_id,))
                thread_ids = [int(row["thread_id"]) for row in cursor.fetchall()]
                if thread_ids:
                    placeholders = ", ".join(["%s"] * len(thread_ids))
                    cursor.execute(
                        f"SELECT comment_id FROM comments WHERE thread_id IN ({placeholders})",
                        tuple(thread_ids),
                    )
                    comment_ids = [int(row["comment_id"]) for row in cursor.fetchall()]
                    if comment_ids:
                        comment_placeholders = ", ".join(["%s"] * len(comment_ids))
                        cursor.execute(
                            f"DELETE FROM thread_best_answers WHERE comment_id IN ({comment_placeholders})",
                            tuple(comment_ids),
                        )
                        cursor.execute(
                            f"DELETE FROM comment_reports WHERE comment_id IN ({comment_placeholders})",
                            tuple(comment_ids),
                        )
                        cursor.execute(
                            f"DELETE FROM comment_likes WHERE comment_id IN ({comment_placeholders})",
                            tuple(comment_ids),
                        )
                    cursor.execute(f"DELETE FROM thread_best_answers WHERE thread_id IN ({placeholders})", tuple(thread_ids))
                    cursor.execute(f"DELETE FROM thread_reports WHERE thread_id IN ({placeholders})", tuple(thread_ids))
                    cursor.execute(f"DELETE FROM thread_likes WHERE thread_id IN ({placeholders})", tuple(thread_ids))
                    cursor.execute(f"DELETE FROM comments WHERE thread_id IN ({placeholders})", tuple(thread_ids))
                    cursor.execute("DELETE FROM threads WHERE topic_id = %s", (topic_id,))
                cursor.execute("DELETE FROM topics WHERE topic_id = %s", (topic_id,))
            db.commit()
        except Exception:
            db.rollback()
            raise
