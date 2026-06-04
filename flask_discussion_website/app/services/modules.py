from ..db import fetch_all, fetch_one


def get_modules(search=None):
    sql = """
        SELECT m.module_id AS id, m.module_name AS name,
               GROUP_CONCAT(DISTINCT u.user_name ORDER BY u.user_name SEPARATOR ', ') AS moderator_names,
               COUNT(DISTINCT t.topic_id) AS topic_count,
               COUNT(DISTINCT th.thread_id) AS thread_count
        FROM modules m
        LEFT JOIN module_moderator mm ON mm.module_id = m.module_id
        LEFT JOIN users u ON u.user_id = mm.user_id
        LEFT JOIN topics t ON t.module_id = m.module_id
        LEFT JOIN threads th ON th.topic_id = t.topic_id
        WHERE 1=1
    """
    params = []

    if search:
        sql += " AND m.module_name LIKE %s"
        params.append(f"%{search}%")

    sql += """
        GROUP BY m.module_id, m.module_name
        ORDER BY m.module_name
    """
    modules = fetch_all(sql, tuple(params))
    for module in modules:
        module["moderator_label"] = (
            f"Moderators: {module['moderator_names']}"
            if module["moderator_names"]
            else "No moderators assigned."
        )
    return modules


def get_module(module_id):
    return fetch_one(
        """
        SELECT m.module_id AS id, m.module_name AS name,
               GROUP_CONCAT(DISTINCT u.user_name ORDER BY u.user_name SEPARATOR ', ') AS moderator_names
        FROM modules m
        LEFT JOIN module_moderator mm ON mm.module_id = m.module_id
        LEFT JOIN users u ON u.user_id = mm.user_id
        WHERE m.module_id = %s
        GROUP BY m.module_id, m.module_name
        """,
        (module_id,),
    )


def is_module_moderator(module_id, user_id):
    row = fetch_one(
        """
        SELECT 1
        FROM module_moderator
        WHERE module_id = %s AND user_id = %s
        LIMIT 1
        """,
        (module_id, user_id),
    )
    return row is not None
