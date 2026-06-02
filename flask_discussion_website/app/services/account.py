from ..db import execute, fetch_one


def get_user_account(user_id):
    return fetch_one(
        """
        SELECT user_id, user_email, user_password, user_name, is_moderator,
               points_count, enrolled_program, cohort
        FROM users
        WHERE user_id = %s
        """,
        (user_id,),
    )


def get_user_contribution_summary(user_id):
    return fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM threads WHERE user_id = %s) AS thread_count,
            (SELECT COUNT(*) FROM comments WHERE user_id = %s) AS comment_count,
            (SELECT COALESCE(SUM(likes_count), 0) FROM threads WHERE user_id = %s) AS thread_likes,
            (SELECT COALESCE(SUM(likes_count), 0) FROM comments WHERE user_id = %s) AS comment_likes
        """,
        (user_id, user_id, user_id, user_id),
    )


def update_user_profile(user_id, name, email, enrolled_program, cohort):
    return execute(
        """
        UPDATE users
        SET user_name = %s,
            user_email = %s,
            enrolled_program = %s,
            cohort = %s
        WHERE user_id = %s
        """,
        (name, email, enrolled_program, cohort, user_id),
    )


def update_user_password(user_id, password):
    return execute(
        "UPDATE users SET user_password = %s WHERE user_id = %s",
        (password, user_id),
    )
