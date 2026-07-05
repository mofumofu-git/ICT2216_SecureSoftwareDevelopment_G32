from ..db import db_helper
from ..models import Module
from ..security_utils.validation import sql_like_contains


class ModuleRepository:
    def find_all(self, search=None, user_id=None):
        sql = """
            SELECT m.module_id AS id,
                   m.module_code,
                   m.module_name,
                   CONCAT(m.module_code, ' ', m.module_name) AS name,
                   m.module_description,
                   GROUP_CONCAT(DISTINCT mp.program_name ORDER BY mp.program_name SEPARATOR ', ') AS module_programs,
                   GROUP_CONCAT(DISTINCT u.user_name ORDER BY u.user_name SEPARATOR ', ') AS moderator_names,
                   COUNT(DISTINCT t.topic_id) AS topic_count,
                   COUNT(DISTINCT th.thread_id) AS thread_count
            FROM modules m
            LEFT JOIN module_moderator mm ON mm.module_id = m.module_id
            LEFT JOIN users u ON u.user_id = mm.user_id
            LEFT JOIN module_program mp ON mp.module_id = m.module_id
            LEFT JOIN topics t ON t.module_id = m.module_id
            LEFT JOIN threads th ON th.topic_id = t.topic_id AND th.is_deleted = 0
            WHERE 1=1
        """
        params = []

        if user_id is not None:
            user = db_helper.fetch_one(
                "SELECT enrolled_program FROM users WHERE user_id = %s",
                (user_id,),
            )
            enrolled_program = user["enrolled_program"] if user else ""
            sql += """
                AND (
                    EXISTS (
                        SELECT 1 FROM user_module um
                        WHERE um.module_id = m.module_id AND um.user_id = %s
                    )
                    OR EXISTS (
                        SELECT 1 FROM module_moderator mm_access
                        WHERE mm_access.module_id = m.module_id AND mm_access.user_id = %s
                    )
                    OR EXISTS (
                        SELECT 1 FROM module_program mp_access
                        WHERE mp_access.module_id = m.module_id
                          AND mp_access.program_name = %s
                    )
                )
            """
            params.extend([user_id, user_id, enrolled_program])

        if search:
            sql += " AND m.module_name LIKE %s ESCAPE '\\\\'"
            params.append(sql_like_contains(search))

        sql += """
            GROUP BY m.module_id, m.module_code, m.module_name, m.module_description
            ORDER BY m.module_code, m.module_name
        """
        rows = db_helper.fetch_all(sql, tuple(params))
        return [Module.from_row(row) for row in rows]

    def find_by_id(self, module_id):
        row = db_helper.fetch_one(
            """
            SELECT m.module_id AS id,
                   m.module_code,
                   m.module_name,
                   CONCAT(m.module_code, ' ', m.module_name) AS name,
                   m.module_description,
                   GROUP_CONCAT(DISTINCT mp.program_name ORDER BY mp.program_name SEPARATOR ', ') AS module_programs,
                   GROUP_CONCAT(DISTINCT u.user_name ORDER BY u.user_name SEPARATOR ', ') AS moderator_names
            FROM modules m
            LEFT JOIN module_moderator mm ON mm.module_id = m.module_id
            LEFT JOIN users u ON u.user_id = mm.user_id
            LEFT JOIN module_program mp ON mp.module_id = m.module_id
            WHERE m.module_id = %s
            GROUP BY m.module_id, m.module_code, m.module_name, m.module_description
            """,
            (module_id,),
        )
        return Module.from_row(row)

    def is_module_moderator(self, module_id, user_id):
        row = db_helper.fetch_one(
            """
            SELECT 1
            FROM module_moderator
            WHERE module_id = %s AND user_id = %s
            LIMIT 1
            """,
            (module_id, user_id),
        )
        return row is not None

    def user_has_module_access(self, module_id, user_id):
        user = db_helper.fetch_one(
            "SELECT enrolled_program FROM users WHERE user_id = %s",
            (user_id,),
        )
        enrolled_program = user["enrolled_program"] if user else ""
        program_row = db_helper.fetch_one(
            """
            SELECT 1
            FROM module_program mp
            WHERE mp.module_id = %s
              AND mp.program_name = %s
            LIMIT 1
            """,
            (module_id, enrolled_program),
        )
        if program_row is not None:
            return True
        row = db_helper.fetch_one(
            """
            SELECT 1
            FROM user_module
            WHERE module_id = %s AND user_id = %s
            LIMIT 1
            """,
            (module_id, user_id),
        )
        return row is not None or self.is_module_moderator(module_id, user_id)
