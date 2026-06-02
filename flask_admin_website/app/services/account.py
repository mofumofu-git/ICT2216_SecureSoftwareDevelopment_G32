from ..db import execute, fetch_one, get_admin_db


def get_admin_account(admin_id):
    return fetch_one(
        get_admin_db(),
        """
        SELECT admin_id, admin_email, admin_password, admin_name
        FROM admins
        WHERE admin_id = %s
        """,
        (admin_id,),
    )


def admin_email_exists(email, admin_id):
    return fetch_one(
        get_admin_db(),
        """
        SELECT admin_id
        FROM admins
        WHERE LOWER(admin_email) = LOWER(%s)
          AND admin_id <> %s
        LIMIT 1
        """,
        (email, admin_id),
    ) is not None


def admin_name_exists(name, admin_id):
    return fetch_one(
        get_admin_db(),
        """
        SELECT admin_id
        FROM admins
        WHERE LOWER(admin_name) = LOWER(%s)
          AND admin_id <> %s
        LIMIT 1
        """,
        (name, admin_id),
    ) is not None


def update_admin_profile(admin_id, name, email):
    return execute(
        get_admin_db(),
        """
        UPDATE admins
        SET admin_name = %s,
            admin_email = %s
        WHERE admin_id = %s
        """,
        (name, email, admin_id),
    )


def update_admin_password(admin_id, password):
    return execute(
        get_admin_db(),
        "UPDATE admins SET admin_password = %s WHERE admin_id = %s",
        (password, admin_id),
    )
