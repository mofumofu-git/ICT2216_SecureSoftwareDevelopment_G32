import hmac
from datetime import datetime

from ..security_utils.data_protection import blind_index, encrypt_value
from ..db import db_helper
from ..models import Admin


class AdminRepository:
    MAX_OTP_ATTEMPTS = 3

    def find_by_email(self, email):
        row = db_helper.fetch_one(
            db_helper.get_admin_db(),
            """
            SELECT admin_id, admin_email, admin_password_hash AS admin_password, admin_name
            FROM admins
            WHERE admin_email_lookup = %s
            LIMIT 1
            """,
            (blind_index(email, "admin_email"),),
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

    def create_login_otp(self, admin_id, challenge_id, otp_hmac, expires_at):
        db = db_helper.get_admin_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    "SELECT admin_id FROM admins WHERE admin_id = %s FOR UPDATE",
                    (admin_id,),
                )
                cursor.execute(
                    "UPDATE admin_login_otps SET used_at = NOW() "
                    "WHERE admin_id = %s AND used_at IS NULL",
                    (admin_id,),
                )
                cursor.execute(
                    "INSERT INTO admin_login_otps "
                    "(challenge_id, admin_id, otp_hmac, expires_at) "
                    "VALUES (%s, %s, %s, %s)",
                    (challenge_id, admin_id, otp_hmac, expires_at),
                )
            db.commit()
        except Exception:
            db.rollback()
            raise
        return challenge_id

    def consume_login_otp(self, challenge_id, admin_id, candidate_hmac):
        db = db_helper.get_admin_db()
        try:
            with db.cursor() as cursor:
                cursor.execute(
                    "SELECT otp_hmac, expires_at, failed_attempts, used_at "
                    "FROM admin_login_otps "
                    "WHERE challenge_id = %s AND admin_id = %s FOR UPDATE",
                    (challenge_id, admin_id),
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
                        "UPDATE admin_login_otps SET used_at = NOW() "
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
                        "UPDATE admin_login_otps SET failed_attempts = %s, "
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
                    "UPDATE admin_login_otps SET used_at = NOW() "
                    "WHERE challenge_id = %s AND used_at IS NULL",
                    (challenge_id,),
                )
            db.commit()
            return "valid"
        except Exception:
            db.rollback()
            raise

    def invalidate_login_otp(self, challenge_id, admin_id):
        return db_helper.execute(
            db_helper.get_admin_db(),
            "UPDATE admin_login_otps SET used_at = NOW() "
            "WHERE challenge_id = %s AND admin_id = %s AND used_at IS NULL",
            (challenge_id, admin_id),
        )

    def email_exists_for_other_admin(self, email, admin_id):
        return db_helper.fetch_one(
            db_helper.get_admin_db(),
            """
            SELECT admin_id
            FROM admins
            WHERE admin_email_lookup = %s
              AND admin_id <> %s
            LIMIT 1
            """,
            (blind_index(email, "admin_email"), admin_id),
        ) is not None

    def name_exists_for_other_admin(self, name, admin_id):
        return db_helper.fetch_one(
            db_helper.get_admin_db(),
            """
            SELECT admin_id
            FROM admins
            WHERE admin_name_lookup = %s
              AND admin_id <> %s
            LIMIT 1
            """,
            (blind_index(name, "admin_name"), admin_id),
        ) is not None

    def update_profile(self, admin: Admin):
        return db_helper.execute(
            db_helper.get_admin_db(),
            """
            UPDATE admins
            SET admin_name = %s,
                admin_name_lookup = %s,
                admin_email = %s,
                admin_email_lookup = %s
            WHERE admin_id = %s
            """,
            (
                encrypt_value(admin.admin_name, "admin_name"),
                blind_index(admin.admin_name, "admin_name"),
                encrypt_value(admin.admin_email, "admin_email"),
                blind_index(admin.admin_email, "admin_email"),
                admin.admin_id,
            ),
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
