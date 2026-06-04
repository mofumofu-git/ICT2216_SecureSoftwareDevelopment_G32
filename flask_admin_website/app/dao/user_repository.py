from ..db import execute, fetch_all, fetch_one, get_site_db
from ..models import User


def _to_user(row):
    return User(
        user_id=int(row["user_id"]),
        user_name=row["user_name"],
        user_email=row.get("user_email", ""),
        user_password_hash=row.get("user_password_hash", ""),
        is_moderator=bool(row.get("is_moderator", False)),
        account_status=row.get("account_status", "active"),
    )


def find_by_role(is_moderator):
    rows = fetch_all(
        get_site_db(),
        """
        SELECT user_id, user_name, user_email, is_moderator
        FROM users
        WHERE is_moderator = %s
        ORDER BY user_name
        """,
        (1 if is_moderator else 0,),
    )
    return [_to_user(row) for row in rows]


def find_moderators():
    rows = fetch_all(
        get_site_db(),
        """
        SELECT user_id, user_name, user_email, is_moderator
        FROM users
        WHERE is_moderator = 1
        ORDER BY user_name
        """,
    )
    return [_to_user(row) for row in rows]


def email_exists(email):
    return fetch_one(
        get_site_db(),
        "SELECT user_id FROM users WHERE LOWER(user_email) = LOWER(%s) LIMIT 1",
        (email,),
    ) is not None


def insert_user(user: User) -> int:
    return execute(
        get_site_db(),
        """
        INSERT INTO users (user_email, user_password_hash, user_name, is_moderator, account_status)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            user.user_email,
            user.user_password_hash,
            user.user_name,
            1 if user.is_moderator else 0,
            user.account_status,
        ),
    )


def find_topic_ids_by_user(user_id, cursor):
    cursor.execute("SELECT topic_id FROM topics WHERE user_id = %s", (user_id,))
    return [int(row["topic_id"]) for row in cursor.fetchall()]


def find_thread_ids_by_user(user_id, cursor):
    cursor.execute("SELECT thread_id FROM threads WHERE user_id = %s", (user_id,))
    return [int(row["thread_id"]) for row in cursor.fetchall()]


def find_thread_ids_by_topics(topic_ids, cursor):
    if not topic_ids:
        return []
    placeholders = ", ".join(["%s"] * len(topic_ids))
    cursor.execute(
        f"SELECT thread_id FROM threads WHERE topic_id IN ({placeholders})",
        tuple(topic_ids),
    )
    return [int(row["thread_id"]) for row in cursor.fetchall()]


def find_comment_ids_by_threads(thread_ids, cursor):
    if not thread_ids:
        return []
    placeholders = ", ".join(["%s"] * len(thread_ids))
    cursor.execute(
        f"SELECT comment_id FROM comments WHERE thread_id IN ({placeholders})",
        tuple(thread_ids),
    )
    return [int(row["comment_id"]) for row in cursor.fetchall()]


def find_comment_ids_by_user(user_id, cursor):
    cursor.execute("SELECT comment_id FROM comments WHERE user_id = %s", (user_id,))
    return [int(row["comment_id"]) for row in cursor.fetchall()]


def delete_user_graph(user_id, thread_ids, comment_ids, own_comment_ids):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            _delete_comment_dependencies(cursor, comment_ids)
            _delete_thread_dependencies(cursor, thread_ids)
            _delete_threads_and_comments(cursor, thread_ids)
            _delete_comment_dependencies(cursor, own_comment_ids)
            cursor.execute("DELETE FROM comments WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM thread_best_answers WHERE selected_by_user_id = %s", (user_id,))
            cursor.execute("DELETE FROM comment_likes WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM thread_likes WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM comment_reports WHERE user_id = %s OR reviewed_by = %s", (user_id, user_id))
            cursor.execute("DELETE FROM thread_reports WHERE user_id = %s OR reviewed_by = %s", (user_id, user_id))
            cursor.execute("DELETE FROM module_moderator WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM topics WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise


def collect_user_delete_graph(user_id):
    db = get_site_db()
    with db.cursor() as cursor:
        topic_ids = find_topic_ids_by_user(user_id, cursor)
        thread_ids = find_thread_ids_by_user(user_id, cursor)
        thread_ids.extend(find_thread_ids_by_topics(topic_ids, cursor))
        thread_ids = sorted(set(thread_ids))
        comment_ids = find_comment_ids_by_threads(thread_ids, cursor)
        own_comment_ids = find_comment_ids_by_user(user_id, cursor)
    return thread_ids, comment_ids, own_comment_ids


def _delete_comment_dependencies(cursor, comment_ids):
    if not comment_ids:
        return
    placeholders = ", ".join(["%s"] * len(comment_ids))
    params = tuple(comment_ids)
    cursor.execute(f"DELETE FROM thread_best_answers WHERE comment_id IN ({placeholders})", params)
    cursor.execute(f"DELETE FROM comment_likes WHERE comment_id IN ({placeholders})", params)
    cursor.execute(f"DELETE FROM comment_reports WHERE comment_id IN ({placeholders})", params)


def _delete_thread_dependencies(cursor, thread_ids):
    if not thread_ids:
        return
    placeholders = ", ".join(["%s"] * len(thread_ids))
    params = tuple(thread_ids)
    cursor.execute(f"DELETE FROM thread_best_answers WHERE thread_id IN ({placeholders})", params)
    cursor.execute(f"DELETE FROM thread_likes WHERE thread_id IN ({placeholders})", params)
    cursor.execute(f"DELETE FROM thread_reports WHERE thread_id IN ({placeholders})", params)


def _delete_threads_and_comments(cursor, thread_ids):
    if not thread_ids:
        return
    placeholders = ", ".join(["%s"] * len(thread_ids))
    params = tuple(thread_ids)
    cursor.execute(f"DELETE FROM comments WHERE thread_id IN ({placeholders})", params)
    cursor.execute(f"DELETE FROM threads WHERE thread_id IN ({placeholders})", params)
