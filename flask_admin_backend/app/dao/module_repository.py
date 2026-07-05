from ..db import db_helper
from ..models import Module, ModuleAssignment


class ModuleRepository:
    def find_all_with_counts(self):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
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
        return [self._to_module(row) for row in rows]

    def find_by_id(self, module_id):
        row = db_helper.fetch_one(
            db_helper.get_site_db(),
            """
            SELECT m.module_id, m.module_code, m.module_name, m.module_description,
                   COUNT(DISTINCT t.topic_id) AS topic_count,
                   COUNT(DISTINCT th.thread_id) AS thread_count
            FROM modules m
            LEFT JOIN topics t ON t.module_id = m.module_id
            LEFT JOIN threads th ON th.topic_id = t.topic_id AND th.is_deleted = 0
            WHERE m.module_id = %s
            GROUP BY m.module_id, m.module_code, m.module_name, m.module_description
            """,
            (module_id,),
        )
        return self._to_module(row) if row else None

    def find_assignments(self):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            """
            SELECT mm.module_id, mm.user_id, u.user_name
            FROM module_moderator mm
            JOIN users u ON u.user_id = mm.user_id
            ORDER BY u.user_name
            """,
        )
        assignments = [
            ModuleAssignment(
                module_id=int(row["module_id"]),
                user_id=int(row["user_id"]),
                user_name=row["user_name"],
            )
            for row in rows
        ]
        return sorted(assignments, key=lambda assignment: assignment.user_name.casefold())

    def find_access_assignments(self):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            """
            SELECT um.module_id, um.user_id, u.user_name
            FROM user_module um
            JOIN users u ON u.user_id = um.user_id
            ORDER BY u.user_name
            """,
        )
        assignments = [
            ModuleAssignment(
                module_id=int(row["module_id"]),
                user_id=int(row["user_id"]),
                user_name=row["user_name"],
            )
            for row in rows
        ]
        return sorted(assignments, key=lambda assignment: assignment.user_name.casefold())

    def find_program_assignments(self):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            """
            SELECT module_id, program_name
            FROM module_program
            ORDER BY program_name
            """,
        )
        return [(int(row["module_id"]), row["program_name"]) for row in rows]

    def find_program_options(self):
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            """
            SELECT enrolled_program AS program_name, 1 AS _protected_program_name
            FROM users
            WHERE enrolled_program IS NOT NULL AND enrolled_program <> ''
            UNION
            SELECT program_name, 0 AS _protected_program_name
            FROM module_program
            ORDER BY program_name
            """,
        )
        return sorted({row["program_name"] for row in rows}, key=str.casefold)

    def replace_programs(self, module_id: int, program_names: list[str]):
        db = db_helper.get_site_db()
        try:
            with db.cursor() as cursor:
                cursor.execute("DELETE FROM module_program WHERE module_id = %s", (module_id,))
                for program_name in program_names:
                    cursor.execute(
                        "INSERT INTO module_program (module_id, program_name) VALUES (%s, %s)",
                        (module_id, program_name),
                    )
            db.commit()
        except Exception:
            db.rollback()
            raise

    def module_code_exists(self, code, exclude_module_id=None):
        sql = "SELECT module_id FROM modules WHERE module_code = %s"
        params = [code]
        if exclude_module_id is not None:
            sql += " AND module_id <> %s"
            params.append(exclude_module_id)
        rows = db_helper.fetch_all(
            db_helper.get_site_db(),
            sql,
            tuple(params),
        )
        return bool(rows)

    def insert_module(self, module: Module):
        return db_helper.execute(
            db_helper.get_site_db(),
            """
            INSERT INTO modules (module_code, module_name, module_description)
            VALUES (%s, %s, %s)
            """,
            (module.module_code, module.module_name, module.module_description),
        )

    def update_module(self, module: Module):
        return db_helper.execute(
            db_helper.get_site_db(),
            """
            UPDATE modules
            SET module_code = %s,
                module_name = %s,
                module_description = %s
            WHERE module_id = %s
            """,
            (module.module_code, module.module_name, module.module_description, module.module_id),
        )

    def replace_moderators(self, module_id: int, assignments: list[ModuleAssignment]):
        db = db_helper.get_site_db()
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

    def replace_access_users(self, module_id: int, assignments: list[ModuleAssignment]):
        db = db_helper.get_site_db()
        try:
            with db.cursor() as cursor:
                cursor.execute("DELETE FROM user_module WHERE module_id = %s", (module_id,))
                for assignment in assignments:
                    cursor.execute(
                        "INSERT INTO user_module (module_id, user_id) VALUES (%s, %s)",
                        (assignment.module_id, assignment.user_id),
                    )
            db.commit()
        except Exception:
            db.rollback()
            raise

    def collect_module_delete_graph(self, module_id):
        db = db_helper.get_site_db()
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

    def delete_module_graph(self, module_id, thread_ids, comment_ids):
        db = db_helper.get_site_db()
        try:
            with db.cursor() as cursor:
                self._delete_comment_dependencies(cursor, comment_ids)
                self._delete_thread_dependencies(cursor, thread_ids)
                if thread_ids:
                    placeholders = ", ".join(["%s"] * len(thread_ids))
                    cursor.execute(f"DELETE FROM comments WHERE thread_id IN ({placeholders})", tuple(thread_ids))
                    cursor.execute(f"DELETE FROM threads WHERE thread_id IN ({placeholders})", tuple(thread_ids))

                cursor.execute("DELETE FROM topics WHERE module_id = %s", (module_id,))
                cursor.execute("DELETE FROM user_module WHERE module_id = %s", (module_id,))
                cursor.execute("DELETE FROM module_moderator WHERE module_id = %s", (module_id,))
                cursor.execute("DELETE FROM module_program WHERE module_id = %s", (module_id,))
                cursor.execute("DELETE FROM modules WHERE module_id = %s", (module_id,))
            db.commit()
        except Exception:
            db.rollback()
            raise

    def _to_module(self, row):
        return Module(
            module_id=int(row["module_id"]),
            module_code=row["module_code"],
            module_name=row["module_name"],
            module_description=row["module_description"],
            topic_count=int(row["topic_count"]),
            thread_count=int(row["thread_count"]),
        )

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
