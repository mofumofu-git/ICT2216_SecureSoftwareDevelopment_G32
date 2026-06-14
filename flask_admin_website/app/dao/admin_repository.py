from ..db import db_helper
from ..models import Admin


class AdminRepository:
    def find_by_email(self, email):
        row = db_helper.fetch_one(
            db_helper.get_admin_db(),
            """
            SELECT admin_id, admin_email, admin_password_hash AS admin_password, admin_name
            FROM admins
            WHERE LOWER(admin_email) = LOWER(%s)
            LIMIT 1
            """,
            (email,),
        )
        return self._to_admin(row)

    def find_by_id(self, admin_id):
        row = db_helper.fetch_one(
            db_helper.get_admin_db(),
            """
            SELECT admin_id, admin_email, admin_password_hash AS admin_password, admin_name
            FROM admins
            WHERE admin_id = %s
            """,
            (admin_id,),
        )
        return self._to_admin(row)

    def email_exists_for_other_admin(self, email, admin_id):
        return db_helper.fetch_one(
            db_helper.get_admin_db(),
            """
            SELECT admin_id
            FROM admins
            WHERE LOWER(admin_email) = LOWER(%s)
              AND admin_id <> %s
            LIMIT 1
            """,
            (email, admin_id),
        ) is not None

    def name_exists_for_other_admin(self, name, admin_id):
        return db_helper.fetch_one(
            db_helper.get_admin_db(),
            """
            SELECT admin_id
            FROM admins
            WHERE LOWER(admin_name) = LOWER(%s)
              AND admin_id <> %s
            LIMIT 1
            """,
            (name, admin_id),
        ) is not None

    def update_profile(self, admin: Admin):
        return db_helper.execute(
            db_helper.get_admin_db(),
            """
            UPDATE admins
            SET admin_name = %s,
                admin_email = %s
            WHERE admin_id = %s
            """,
            (admin.admin_name, admin.admin_email, admin.admin_id),
        )

    def update_password(self, admin: Admin):
        return db_helper.execute(
            db_helper.get_admin_db(),
            "UPDATE admins SET admin_password_hash = %s WHERE admin_id = %s",
            (admin.admin_password, admin.admin_id),
        )

    def _to_admin(self, row):
        if row is None:
            return None
        return Admin(
            admin_id=int(row["admin_id"]),
            admin_email=row["admin_email"],
            admin_password=row["admin_password"],
            admin_name=row["admin_name"],
        )
