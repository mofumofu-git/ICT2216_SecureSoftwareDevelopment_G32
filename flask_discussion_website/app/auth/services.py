from ..db import execute, fetch_one


def get_user_by_email(email):
    return fetch_one(
        """
        SELECT user_id, user_email, user_password_hash AS user_password,
               user_name, is_moderator, points_count
        FROM users
        WHERE LOWER(user_email) = LOWER(%s)
        LIMIT 1
        """,
        (email,),
    )


def create_user(email, password, name, enrolled_program, cohort):
    return execute(
        """
        INSERT INTO users
            (user_email, user_password_hash, user_name, is_moderator, points_count, enrolled_program, cohort, account_status)
        VALUES
            (%s, %s, %s, 0, 0, %s, %s, 'active')
        """,
        (email, password, name, enrolled_program, cohort),
    )
