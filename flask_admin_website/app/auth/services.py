from ..db import fetch_one, get_admin_db


def get_admin_by_email(email):
    return fetch_one(
        get_admin_db(),
        """
        SELECT admin_id, admin_email, admin_password, admin_name
        FROM admins
        WHERE LOWER(admin_email) = LOWER(%s)
        LIMIT 1
        """,
        (email,),
    )
