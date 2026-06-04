from ..db import execute, fetch_all, fetch_one, get_site_db


def get_users_by_role(is_moderator):
    return fetch_all(
        get_site_db(),
        """
        SELECT user_id, user_name, user_email
        FROM users
        WHERE is_moderator = %s
        ORDER BY user_name
        """,
        (1 if is_moderator else 0,),
    )


def user_email_exists(email):
    return fetch_one(
        get_site_db(),
        "SELECT user_id FROM users WHERE LOWER(user_email) = LOWER(%s) LIMIT 1",
        (email,),
    ) is not None


def create_user(name, email, password, is_moderator):
    return execute(
        get_site_db(),
        """
        INSERT INTO users (user_email, user_password, user_name, is_moderator)
        VALUES (%s, %s, %s, %s)
        """,
        (email, password, name, 1 if is_moderator else 0),
    )


def delete_user(user_id):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute("SELECT topic_id FROM topics WHERE user_id = %s", (user_id,))
            topic_ids = [int(row["topic_id"]) for row in cursor.fetchall()]

            cursor.execute("SELECT thread_id FROM threads WHERE user_id = %s", (user_id,))
            thread_ids = [int(row["thread_id"]) for row in cursor.fetchall()]

            if topic_ids:
                placeholders = ", ".join(["%s"] * len(topic_ids))
                cursor.execute(
                    f"SELECT thread_id FROM threads WHERE topic_id IN ({placeholders})",
                    tuple(topic_ids),
                )
                thread_ids.extend(int(row["thread_id"]) for row in cursor.fetchall())

            thread_ids = sorted(set(thread_ids))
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
                        f"DELETE FROM user_votes WHERE target_type = 'comment' AND target_id IN ({comment_placeholders})",
                        tuple(comment_ids),
                    )
                    cursor.execute(
                        f"DELETE FROM reports WHERE target_type = 'comment' AND target_id IN ({comment_placeholders})",
                        tuple(comment_ids),
                    )

                cursor.execute(
                    f"DELETE FROM user_votes WHERE target_type = 'thread' AND target_id IN ({placeholders})",
                    tuple(thread_ids),
                )
                cursor.execute(
                    f"DELETE FROM reports WHERE target_type = 'thread' AND target_id IN ({placeholders})",
                    tuple(thread_ids),
                )
                cursor.execute(
                    f"DELETE FROM comments WHERE thread_id IN ({placeholders})",
                    tuple(thread_ids),
                )
                cursor.execute(
                    f"DELETE FROM threads WHERE thread_id IN ({placeholders})",
                    tuple(thread_ids),
                )

            cursor.execute("DELETE FROM comments WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM user_votes WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM reports WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM module_moderator WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM topics WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise
