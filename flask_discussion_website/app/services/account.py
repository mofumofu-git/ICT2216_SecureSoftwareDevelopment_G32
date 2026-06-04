from ..db import execute, fetch_one


def get_user_account(user_id):
    return fetch_one(
        """
        SELECT user_id, user_email, user_password_hash AS user_password,
               user_name, is_moderator,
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
            (SELECT COUNT(*) FROM threads WHERE user_id = %s AND is_deleted = 0) AS thread_count,
            (SELECT COUNT(*) FROM comments WHERE user_id = %s) AS comment_count,
            (
                SELECT COUNT(*)
                FROM thread_likes tl
                JOIN threads th ON th.thread_id = tl.thread_id
                WHERE th.user_id = %s
            ) AS thread_likes,
            (
                SELECT COUNT(*)
                FROM comment_likes cl
                JOIN comments c ON c.comment_id = cl.comment_id
                WHERE c.user_id = %s
            ) AS comment_likes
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
        "UPDATE users SET user_password_hash = %s WHERE user_id = %s",
        (password, user_id),
    )
