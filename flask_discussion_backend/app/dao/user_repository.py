import hmac
from datetime import datetime

from ..security_utils.data_protection import blind_index, encrypt_value
from ..db import db_helper
from ..models import ContributionSummary, PasswordResetToken, User, UserSessionStatus


class UserRepository:
    MAX_OTP_ATTEMPTS = 3

    def find_by_email(self, email):
        row = db_helper.fetch_one(
            """
            SELECT user_id, user_email, user_password_hash AS user_password,
                   user_name, is_moderator, points_count, account_status
            FROM users
            WHERE user_email_lookup = %s
            LIMIT 1
            """,
            (blind_index(email, "user_email"),),
        )
        return User.from_row(row)

    def insert_user(self, user: User):
        return db_helper.execute(
            """
            INSERT INTO users
                (user_email, user_email_lookup, user_password_hash, user_name,
                 is_moderator, points_count, enrolled_program,
                 cohort, account_status)
            VALUES
                (%s, %s, %s, %s, 0, 0, %s, %s, 'active')
            """,
            (
                encrypt_value(user.user_email, "user_email"),
                blind_index(user.user_email, "user_email"),
                user.user_password,
                encrypt_value(user.user_name, "user_name"),
                encrypt_value(user.enrolled_program, "user_program"),
                encrypt_value(user.cohort, "user_cohort"),
            ),
        )

    def find_account_by_id(self, user_id):
        row = db_helper.fetch_one(
            """
            SELECT user_id, user_email, user_password_hash AS user_password,
                   user_name, is_moderator,
                   points_count, enrolled_program, cohort, account_status
            FROM users
            WHERE user_id = %s
            """,
            (user_id,),
        )
        return User.from_row(row)

    def get_contribution_summary(self, user_id):
        row = db_helper.fetch_one(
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
                ) AS comment_likes,
                (
                    SELECT COUNT(*)
                    FROM thread_best_answers tba
                    JOIN comments c ON c.comment_id = tba.comment_id
                    WHERE c.user_id = %s
                ) AS best_answer_count
            """,
            (user_id, user_id, user_id, user_id, user_id),
        )
        return ContributionSummary.from_row(row)

    def update_profile(self, user: User):
        return db_helper.execute(
            """
            UPDATE users
            SET user_name = %s,
                user_email = %s,
                user_email_lookup = %s,
                enrolled_program = %s,
                cohort = %s
            WHERE user_id = %s
            """,
            (
                encrypt_value(user.user_name, "user_name"),
                encrypt_value(user.user_email, "user_email"),
                blind_index(user.user_email, "user_email"),
                encrypt_value(user.enrolled_program, "user_program"),
                encrypt_value(user.cohort, "user_cohort"),
                user.user_id,
            ),
        )

    def update_password(self, user: User):
        return db_helper.execute(
            "UPDATE users SET user_password_hash = %s WHERE user_id = %s",
            (user.user_password, user.user_id),
        )

    def find_points_by_id(self, user_id):
        row = db_helper.fetch_one(
            "SELECT points_count FROM users WHERE user_id = %s",
            (user_id,),
        )
        return UserSessionStatus.from_row(row)

    def find_session_status_by_id(self, user_id):
        row = db_helper.fetch_one(
            "SELECT points_count, account_status, is_moderator FROM users WHERE user_id = %s",
            (user_id,),
        )
        return UserSessionStatus.from_row(row)

    def add_points(self, user_id, points):
        return db_helper.execute(
            "UPDATE users SET points_count = GREATEST(CAST(points_count AS SIGNED) + %s, 0) WHERE user_id = %s",
            (points, user_id),
        )

    def create_password_reset_token(self, user_id, token_hash, expires_at):
        return db_helper.execute(
            """
            INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
            VALUES (%s, %s, %s)
            """,
            (user_id, token_hash, expires_at),
        )

    def create_login_otp(self, user_id, challenge_id, otp_hmac, expires_at):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    "SELECT user_id FROM users WHERE user_id = %s FOR UPDATE",
                    (user_id,),
                )
                cursor.execute(
                    "UPDATE user_login_otps SET used_at = NOW() "
                    "WHERE user_id = %s AND used_at IS NULL",
                    (user_id,),
                )
                cursor.execute(
                    "INSERT INTO user_login_otps "
                    "(challenge_id, user_id, otp_hmac, expires_at) "
                    "VALUES (%s, %s, %s, %s)",
                    (challenge_id, user_id, otp_hmac, expires_at),
                )
            db.commit()
        except Exception:
            db.rollback()
            raise
        return challenge_id

    def consume_login_otp(self, challenge_id, user_id, candidate_hmac):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    "SELECT otp_hmac, expires_at, failed_attempts, used_at "
                    "FROM user_login_otps "
                    "WHERE challenge_id = %s AND user_id = %s FOR UPDATE",
                    (challenge_id, user_id),
                )
                row = cursor.fetchone()
                if row is None:
                    db.rollback()
                    return "invalid"
                if row["used_at"] is not None:
                    db.rollback()
                    return "used"
                if row["expires_at"] <= datetime.now():
                    cursor.execute(
                        "UPDATE user_login_otps SET used_at = NOW() "
                        "WHERE challenge_id = %s",
                        (challenge_id,),
                    )
                    db.commit()
                    return "expired"
                if int(row["failed_attempts"]) >= self.MAX_OTP_ATTEMPTS:
                    db.rollback()
                    return "attempts_exceeded"
                if not hmac.compare_digest(row["otp_hmac"], candidate_hmac):
                    attempts = int(row["failed_attempts"]) + 1
                    cursor.execute(
                        "UPDATE user_login_otps SET failed_attempts = %s, "
                        "used_at = CASE WHEN %s >= %s THEN NOW() ELSE used_at END "
                        "WHERE challenge_id = %s",
                        (attempts, attempts, self.MAX_OTP_ATTEMPTS, challenge_id),
                    )
                    db.commit()
                    return (
                        "attempts_exceeded"
                        if attempts >= self.MAX_OTP_ATTEMPTS
                        else "incorrect"
                    )
                cursor.execute(
                    "UPDATE user_login_otps SET used_at = NOW() "
                    "WHERE challenge_id = %s AND used_at IS NULL",
                    (challenge_id,),
                )
            db.commit()
            return "valid"
        except Exception:
            db.rollback()
            raise

    def invalidate_login_otp(self, challenge_id, user_id):
        return db_helper.execute(
            "UPDATE user_login_otps SET used_at = NOW() "
            "WHERE challenge_id = %s AND user_id = %s AND used_at IS NULL",
            (challenge_id, user_id),
        )

    def find_valid_password_reset_token(self, token_hash):
        row = db_helper.fetch_one(
            """
            SELECT token_id, user_id,
                   TIMESTAMPDIFF(SECOND, NOW(), expires_at) AS seconds_remaining
            FROM password_reset_tokens
            WHERE token_hash = %s
              AND used_at IS NULL
              AND expires_at > NOW()
            LIMIT 1
            """,
            (token_hash,),
        )
        return PasswordResetToken.from_row(row)

    def mark_password_reset_token_used(self, token_id):
        return db_helper.execute(
            "UPDATE password_reset_tokens SET used_at = NOW() WHERE token_id = %s",
            (token_id,),
        )

    def update_password_and_use_reset_token(self, user: User, token_id):
        db = db_helper.get_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    "UPDATE users SET user_password_hash = %s WHERE user_id = %s",
                    (user.user_password, user.user_id),
                )
                cursor.execute(
                    """
                    UPDATE password_reset_tokens
                    SET used_at = NOW()
                    WHERE token_id = %s
                      AND used_at IS NULL
                      AND expires_at > NOW()
                    """,
                    (token_id,),
                )
                if getattr(cursor, "rowcount", 1) != 1:
                    raise ValueError("This reset link is invalid or expired.")
            db.commit()
        except Exception:
            db.rollback()
            raise
