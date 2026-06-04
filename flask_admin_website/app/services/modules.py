from ..db import execute, fetch_all, get_site_db


def get_modules():
    return fetch_all(
        get_site_db(),
        """
        SELECT m.module_id, m.module_name,
               COUNT(DISTINCT t.topic_id) AS topic_count,
               COUNT(DISTINCT th.thread_id) AS thread_count
        FROM modules m
        LEFT JOIN topics t ON t.module_id = m.module_id
        LEFT JOIN threads th ON th.topic_id = t.topic_id
        GROUP BY m.module_id, m.module_name
        ORDER BY m.module_name
        """,
    )


def get_moderator_users():
    return fetch_all(
        get_site_db(),
        "SELECT user_id, user_name FROM users WHERE is_moderator = 1 ORDER BY user_name",
    )


def get_module_assignments():
    rows = fetch_all(
        get_site_db(),
        """
        SELECT mm.module_id, mm.user_id, u.user_name
        FROM module_moderator mm
        JOIN users u ON u.user_id = mm.user_id
        ORDER BY u.user_name
        """,
    )
    assigned_ids = {}
    assigned_names = {}
    for row in rows:
        module_id = int(row["module_id"])
        assigned_ids.setdefault(module_id, []).append(int(row["user_id"]))
        assigned_names.setdefault(module_id, []).append(row["user_name"])
    return assigned_ids, assigned_names


def get_module_page_data():
    modules = get_modules()
    moderator_users = get_moderator_users()
    assigned_ids, assigned_names = get_module_assignments()

    for module in modules:
        module_id = int(module["module_id"])
        module["assigned_ids"] = assigned_ids.get(module_id, [])
        module["assigned_names"] = assigned_names.get(module_id, [])
        module["has_assigned_moderators"] = bool(module["assigned_names"])
        module["moderators"] = [
            {
                "user_id": user["user_id"],
                "user_name": user["user_name"],
                "data_name": user["user_name"].lower(),
                "is_assigned": int(user["user_id"]) in module["assigned_ids"],
            }
            for user in moderator_users
        ]

    return modules, moderator_users


def create_module(name):
    return execute(
        get_site_db(),
        "INSERT INTO modules (module_name) VALUES (%s)",
        (name,),
    )


def update_module_moderators(module_id, moderator_ids):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute("DELETE FROM module_moderator WHERE module_id = %s", (module_id,))
            for moderator_id in moderator_ids:
                cursor.execute(
                    "INSERT INTO module_moderator (module_id, user_id) VALUES (%s, %s)",
                    (module_id, moderator_id),
                )
        db.commit()
    except Exception:
        db.rollback()
        raise


def delete_module(module_id):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute(
                """
                SELECT th.thread_id
                FROM threads th
                JOIN topics top ON top.topic_id = th.topic_id
                WHERE top.module_id = %s
                """,
                (module_id,),
            )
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

            cursor.execute("DELETE FROM topics WHERE module_id = %s", (module_id,))
            cursor.execute("DELETE FROM module_moderator WHERE module_id = %s", (module_id,))
            cursor.execute("DELETE FROM modules WHERE module_id = %s", (module_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise
