from ..security_utils.data_protection import blind_index, encrypt_value
from ..db import db_helper
from ..models import User


class UserRepository:
    def find_all(self):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            """
            SELECT user_id, user_name, user_email, is_moderator, account_status,
                   enrolled_program, cohort
            FROM users
            ORDER BY user_name
            """,
        )
        return sorted(
            (self._to_user(row) for row in rows),
            key=lambda user: user.user_name.casefold(),
        )

    def find_by_role(self, is_moderator):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            """
            SELECT user_id, user_name, user_email, is_moderator, account_status,
                   enrolled_program, cohort
            FROM users
            WHERE is_moderator = %s
            ORDER BY user_name
            """,
            (1 if is_moderator else 0,),
        )
        return sorted(
            (self._to_user(row) for row in rows),
            key=lambda user: user.user_name.casefold(),
        )

    def find_by_id(self, user_id):
        row = db_helper.fetch_one(
            db_helper.get_site_db(),
            """
            SELECT user_id, user_name, user_email, is_moderator, account_status,
                   enrolled_program, cohort
            FROM users
            WHERE user_id = %s
            """,
            (user_id,),
        )
        return self._to_user(row) if row else None

    def find_moderators(self):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            """
            SELECT user_id, user_name, user_email, is_moderator, account_status,
                   enrolled_program, cohort
            FROM users
            WHERE is_moderator = 1
            ORDER BY user_name
            """,
        )
        return sorted(
            (self._to_user(row) for row in rows),
            key=lambda user: user.user_name.casefold(),
        )

    def email_exists(self, email, exclude_user_id=None):
        sql = "SELECT user_id FROM users WHERE user_email_lookup = %s"
        params = [blind_index(email, "user_email")]
        if exclude_user_id is not None:
            sql += " AND user_id <> %s"
            params.append(exclude_user_id)
        sql += " LIMIT 1"
        return db_helper.fetch_one(
            db_helper.get_site_db(),
            sql,
            tuple(params),
        ) is not None

    def insert_user(self, user: User) -> int:
        return db_helper.execute(
            db_helper.get_site_db(),
            """
            INSERT INTO users
                (user_email, user_email_lookup, user_password_hash, user_name,
                 is_moderator, account_status, enrolled_program,
                 cohort)
            VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                encrypt_value(user.user_email, "user_email"),
                blind_index(user.user_email, "user_email"),
                user.user_password_hash,
                encrypt_value(user.user_name, "user_name"),
                1 if user.is_moderator else 0,
                user.account_status,
                encrypt_value(user.enrolled_program, "user_program"),
                encrypt_value(user.cohort, "user_cohort"),
            ),
        )

    def update_moderator_status(self, user: User):
        db = db_helper.get_site_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    "UPDATE users SET is_moderator = %s WHERE user_id = %s",
                    (1 if user.is_moderator else 0, user.user_id),
                )
                if not user.is_moderator:
                    cursor.execute("DELETE FROM module_moderator WHERE user_id = %s", (user.user_id,))
            db.commit()
        except Exception:
            db.rollback()
            raise

    def update_user_details(self, user: User):
        return db_helper.execute(
            db_helper.get_site_db(),
            """
            UPDATE users
            SET user_name = %s,
                user_email = %s,
                user_email_lookup = %s,
                enrolled_program = %s,
                cohort = %s
            WHERE user_id = %s
            """,
            (
                encrypt_value(user.user_name, "user_name"),
                encrypt_value(user.user_email, "user_email"),
                blind_index(user.user_email, "user_email"),
                encrypt_value(user.enrolled_program, "user_program"),
                encrypt_value(user.cohort, "user_cohort"),
                user.user_id,
            ),
        )

    def update_account_status(self, user: User):
        return db_helper.execute(
            db_helper.get_site_db(),
            "UPDATE users SET account_status = %s WHERE user_id = %s",
            (user.account_status, user.user_id),
        )

    def collect_user_delete_graph(self, user_id):
        db = db_helper.get_site_db()
        with db.cursor() as cursor:
            topic_ids = self._find_topic_ids_by_user(user_id, cursor)
            thread_ids = self._find_thread_ids_by_user(user_id, cursor)
            thread_ids.extend(self._find_thread_ids_by_topics(topic_ids, cursor))
            thread_ids = sorted(set(thread_ids))
            comment_ids = self._find_comment_ids_by_threads(thread_ids, cursor)
            own_comment_ids = self._find_comment_ids_by_user(user_id, cursor)
        return thread_ids, comment_ids, own_comment_ids

    def delete_user_graph(self, user_id, thread_ids, comment_ids, own_comment_ids):
        db = db_helper.get_site_db()
        try:
            with db.cursor() as cursor:
                self._delete_comment_dependencies(cursor, comment_ids)
                self._delete_comment_dependencies(cursor, own_comment_ids)
                self._delete_thread_dependencies(cursor, thread_ids)
                self._delete_threads_and_comments(cursor, thread_ids)

                cursor.execute("DELETE FROM comments WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM thread_best_answers WHERE selected_by_user_id = %s", (user_id,))
                cursor.execute("DELETE FROM comment_likes WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM thread_likes WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM comment_reports WHERE user_id = %s OR reviewed_by = %s", (user_id, user_id))
                cursor.execute("DELETE FROM thread_reports WHERE user_id = %s OR reviewed_by = %s", (user_id, user_id))
                cursor.execute("DELETE FROM user_module WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM module_moderator WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM topics WHERE user_id = %s", (user_id,))
                cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
            db.commit()
        except Exception:
            db.rollback()
            raise

    def _to_user(self, row):
        return User(
            user_id=int(row["user_id"]),
            user_name=row["user_name"],
            user_email=row.get("user_email", ""),
            is_moderator=bool(row.get("is_moderator", False)),
            account_status=row.get("account_status", "active"),
            enrolled_program=row.get("enrolled_program", ""),
            cohort=row.get("cohort", ""),
        )

    def _find_topic_ids_by_user(self, user_id, cursor):
        cursor.execute("SELECT topic_id FROM topics WHERE user_id = %s", (user_id,))
        return [int(row["topic_id"]) for row in cursor.fetchall()]

    def _find_thread_ids_by_user(self, user_id, cursor):
        cursor.execute("SELECT thread_id FROM threads WHERE user_id = %s", (user_id,))
        return [int(row["thread_id"]) for row in cursor.fetchall()]

    def _find_thread_ids_by_topics(self, topic_ids, cursor):
        if not topic_ids:
            return []
        placeholders = ", ".join(["%s"] * len(topic_ids))
        cursor.execute(
            f"SELECT thread_id FROM threads WHERE topic_id IN ({placeholders})",
            tuple(topic_ids),
        )
        return [int(row["thread_id"]) for row in cursor.fetchall()]

    def _find_comment_ids_by_threads(self, thread_ids, cursor):
        if not thread_ids:
            return []
        placeholders = ", ".join(["%s"] * len(thread_ids))
        cursor.execute(
            f"SELECT comment_id FROM comments WHERE thread_id IN ({placeholders})",
            tuple(thread_ids),
        )
        return [int(row["comment_id"]) for row in cursor.fetchall()]

    def _find_comment_ids_by_user(self, user_id, cursor):
        cursor.execute("SELECT comment_id FROM comments WHERE user_id = %s", (user_id,))
        return [int(row["comment_id"]) for row in cursor.fetchall()]

    def _delete_comment_dependencies(self, cursor, comment_ids):
        if not comment_ids:
            return
        placeholders = ", ".join(["%s"] * len(comment_ids))
        params = tuple(comment_ids)
        cursor.execute(f"DELETE FROM thread_best_answers WHERE comment_id IN ({placeholders})", params)
        cursor.execute(f"DELETE FROM comment_likes WHERE comment_id IN ({placeholders})", params)
        cursor.execute(f"DELETE FROM comment_reports WHERE comment_id IN ({placeholders})", params)

    def _delete_thread_dependencies(self, cursor, thread_ids):
        if not thread_ids:
            return
        placeholders = ", ".join(["%s"] * len(thread_ids))
        params = tuple(thread_ids)
        cursor.execute(f"DELETE FROM thread_best_answers WHERE thread_id IN ({placeholders})", params)
        cursor.execute(f"DELETE FROM thread_likes WHERE thread_id IN ({placeholders})", params)
        cursor.execute(f"DELETE FROM thread_reports WHERE thread_id IN ({placeholders})", params)

    def _delete_threads_and_comments(self, cursor, thread_ids):
        if not thread_ids:
            return
        placeholders = ", ".join(["%s"] * len(thread_ids))
        params = tuple(thread_ids)
        cursor.execute(f"DELETE FROM comments WHERE thread_id IN ({placeholders})", params)
        cursor.execute(f"DELETE FROM threads WHERE thread_id IN ({placeholders})", params)
