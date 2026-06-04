from ..db import execute, fetch_all, get_site_db
from ..models import Module, ModuleAssignment


def _to_module(row):
    return Module(
        module_id=int(row["module_id"]),
        module_code=row["module_code"],
        module_name=row["module_name"],
        module_description=row["module_description"],
        topic_count=int(row["topic_count"]),
        thread_count=int(row["thread_count"]),
    )


def find_all_with_counts():
    rows = fetch_all(
        get_site_db(),
        """
        SELECT m.module_id, m.module_code, m.module_name, m.module_description,
               COUNT(DISTINCT t.topic_id) AS topic_count,
               COUNT(DISTINCT th.thread_id) AS thread_count
        FROM modules m
        LEFT JOIN topics t ON t.module_id = m.module_id
        LEFT JOIN threads th ON th.topic_id = t.topic_id AND th.is_deleted = 0
        GROUP BY m.module_id, m.module_code, m.module_name, m.module_description
        ORDER BY m.module_code, m.module_name
        """,
    )
    return [_to_module(row) for row in rows]


def find_assignments():
    rows = fetch_all(
        get_site_db(),
        """
        SELECT mm.module_id, mm.user_id, u.user_name
        FROM module_moderator mm
        JOIN users u ON u.user_id = mm.user_id
        ORDER BY u.user_name
        """,
    )
    return [
        ModuleAssignment(
            module_id=int(row["module_id"]),
            user_id=int(row["user_id"]),
            user_name=row["user_name"],
        )
        for row in rows
    ]


def module_code_exists(code):
    rows = fetch_all(get_site_db(), "SELECT module_id FROM modules WHERE module_code = %s", (code,))
    return bool(rows)


def insert_module(module: Module):
    return execute(
        get_site_db(),
        """
        INSERT INTO modules (module_code, module_name, module_description)
        VALUES (%s, %s, %s)
        """,
        (module.module_code, module.module_name, module.module_description),
    )


def replace_moderators(module_id: int, assignments: list[ModuleAssignment]):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            cursor.execute("DELETE FROM module_moderator WHERE module_id = %s", (module_id,))
            for assignment in assignments:
                cursor.execute(
                    "INSERT INTO module_moderator (module_id, user_id) VALUES (%s, %s)",
                    (assignment.module_id, assignment.user_id),
                )
        db.commit()
    except Exception:
        db.rollback()
        raise


def collect_module_delete_graph(module_id):
    db = get_site_db()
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
        comment_ids = []
        if thread_ids:
            placeholders = ", ".join(["%s"] * len(thread_ids))
            cursor.execute(
                f"SELECT comment_id FROM comments WHERE thread_id IN ({placeholders})",
                tuple(thread_ids),
            )
            comment_ids = [int(row["comment_id"]) for row in cursor.fetchall()]
    return thread_ids, comment_ids


def delete_module_graph(module_id, thread_ids, comment_ids):
    db = get_site_db()
    try:
        with db.cursor() as cursor:
            _delete_comment_dependencies(cursor, comment_ids)
            _delete_thread_dependencies(cursor, thread_ids)
            if thread_ids:
                placeholders = ", ".join(["%s"] * len(thread_ids))
                cursor.execute(f"DELETE FROM comments WHERE thread_id IN ({placeholders})", tuple(thread_ids))
                cursor.execute(f"DELETE FROM threads WHERE thread_id IN ({placeholders})", tuple(thread_ids))

            cursor.execute("DELETE FROM topics WHERE module_id = %s", (module_id,))
            cursor.execute("DELETE FROM module_moderator WHERE module_id = %s", (module_id,))
            cursor.execute("DELETE FROM modules WHERE module_id = %s", (module_id,))
        db.commit()
    except Exception:
        db.rollback()
        raise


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
