"""One-shot migration that encrypts legacy account PII before app startup."""

from __future__ import annotations

import hmac
import os

import pymysql
from pymysql.cursors import DictCursor

from .data_protection import (
    DataProtectionError,
    blind_index,
    decrypt_value,
    encrypt_value,
    is_encrypted,
    validate_configuration,
)


def _connect(database: str):
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_USER", "admin_app"),
        password=os.environ.get("DB_PASS", ""),
        database=database,
        cursorclass=DictCursor,
        autocommit=False,
    )


def _column_exists(cursor, database: str, table: str, column: str) -> bool:
    cursor.execute(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s AND column_name = %s
        LIMIT 1
        """,
        (database, table, column),
    )
    return cursor.fetchone() is not None


def _index_exists(cursor, database: str, table: str, index: str) -> bool:
    cursor.execute(
        """
        SELECT 1
        FROM information_schema.statistics
        WHERE table_schema = %s AND table_name = %s AND index_name = %s
        LIMIT 1
        """,
        (database, table, index),
    )
    return cursor.fetchone() is not None


def _add_column(cursor, database: str, table: str, column: str, ddl: str) -> None:
    if not _column_exists(cursor, database, table, column):
        cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {ddl}")


def _drop_index(cursor, database: str, table: str, index: str) -> None:
    if _index_exists(cursor, database, table, index):
        cursor.execute(f"ALTER TABLE `{table}` DROP INDEX `{index}`")


def _add_index(cursor, database: str, table: str, index: str, ddl: str) -> None:
    if not _index_exists(cursor, database, table, index):
        cursor.execute(f"ALTER TABLE `{table}` ADD {ddl}")


def _ciphertext(value: str, field: str) -> str:
    return value if is_encrypted(value) else encrypt_value(value, field)


def _ensure_user_login_otps(cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS user_login_otps (
            challenge_id VARCHAR(64) NOT NULL,
            user_id INT UNSIGNED NOT NULL,
            otp_hmac CHAR(64) NOT NULL,
            expires_at DATETIME NOT NULL,
            failed_attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
            used_at DATETIME NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (challenge_id),
            KEY user_login_otps_user_idx (user_id),
            CONSTRAINT fk_user_login_otps_user
                FOREIGN KEY (user_id) REFERENCES users (user_id)
                ON DELETE CASCADE ON UPDATE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci
        """
    )


def _ensure_admin_login_otps(cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS admin_login_otps (
            challenge_id VARCHAR(64) NOT NULL,
            admin_id INT UNSIGNED NOT NULL,
            otp_hmac CHAR(64) NOT NULL,
            expires_at DATETIME NOT NULL,
            failed_attempts TINYINT UNSIGNED NOT NULL DEFAULT 0,
            used_at DATETIME NULL,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (challenge_id),
            KEY admin_login_otps_admin_idx (admin_id),
            CONSTRAINT fk_admin_login_otps_admin
                FOREIGN KEY (admin_id) REFERENCES admins (admin_id)
                ON DELETE CASCADE ON UPDATE CASCADE
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci
        """
    )


def _verify_users(cursor) -> None:
    cursor.execute(
        """
        SELECT user_id, user_email, user_email_lookup, user_name,
               enrolled_program, cohort
        FROM users
        """
    )
    for row in cursor.fetchall():
        email = decrypt_value(row["user_email"], "user_email")
        decrypt_value(row["user_name"], "user_name")
        decrypt_value(row["enrolled_program"], "user_program")
        decrypt_value(row["cohort"], "user_cohort")
        expected_lookup = blind_index(email, "user_email")
        if not hmac.compare_digest(row.get("user_email_lookup") or "", expected_lookup):
            raise DataProtectionError("User encryption lookup verification failed.")


def _verify_admins(cursor) -> None:
    cursor.execute(
        """
        SELECT admin_id, admin_email, admin_email_lookup,
               admin_name, admin_name_lookup
        FROM admins
        """
    )
    for row in cursor.fetchall():
        email = decrypt_value(row["admin_email"], "admin_email")
        name = decrypt_value(row["admin_name"], "admin_name")
        expected_email_lookup = blind_index(email, "admin_email")
        expected_name_lookup = blind_index(name, "admin_name")
        if not hmac.compare_digest(
            row.get("admin_email_lookup") or "", expected_email_lookup
        ) or not hmac.compare_digest(
            row.get("admin_name_lookup") or "", expected_name_lookup
        ):
            raise DataProtectionError("Administrator encryption lookup verification failed.")


def migrate_website() -> int:
    database_name = os.environ.get("SITE_DB_NAME", "website")
    connection = _connect(database_name)
    migrated = 0
    try:
        with connection.cursor() as cursor:
            _ensure_user_login_otps(cursor)
            _add_column(cursor, database_name, "users", "user_email_lookup", "CHAR(64) NULL")
            _drop_index(cursor, database_name, "users", "users_email_unique")
            cursor.execute(
                "ALTER TABLE users MODIFY user_email TEXT NOT NULL, "
                "MODIFY user_name TEXT NOT NULL, "
                "MODIFY enrolled_program TEXT NOT NULL, MODIFY cohort TEXT NOT NULL"
            )

            cursor.execute(
                "SELECT user_id, user_email, user_name, enrolled_program, cohort FROM users"
            )
            for row in cursor.fetchall():
                email = decrypt_value(row["user_email"], "user_email", allow_plaintext=True)
                name = decrypt_value(row["user_name"], "user_name", allow_plaintext=True)
                decrypt_value(
                    row["enrolled_program"], "user_program", allow_plaintext=True
                )
                cohort = decrypt_value(row["cohort"], "user_cohort", allow_plaintext=True)
                cursor.execute(
                    """
                    UPDATE users
                    SET user_email = %s, user_email_lookup = %s,
                        user_name = %s, enrolled_program = %s, cohort = %s
                    WHERE user_id = %s
                    """,
                    (
                        _ciphertext(row["user_email"], "user_email"),
                        blind_index(email, "user_email"),
                        _ciphertext(row["user_name"], "user_name"),
                        _ciphertext(row["enrolled_program"], "user_program"),
                        _ciphertext(row["cohort"], "user_cohort"),
                        row["user_id"],
                    ),
                )
                migrated += 1

            _verify_users(cursor)
            cursor.execute("ALTER TABLE users MODIFY user_email_lookup CHAR(64) NOT NULL")
            _add_index(
                cursor,
                database_name,
                "users",
                "users_email_lookup_unique",
                "UNIQUE KEY `users_email_lookup_unique` (`user_email_lookup`)",
            )
        connection.commit()
        return migrated
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def migrate_admins() -> int:
    database_name = os.environ.get("ADMIN_DB_NAME", "admin")
    connection = _connect(database_name)
    migrated = 0
    try:
        with connection.cursor() as cursor:
            _ensure_admin_login_otps(cursor)
            _add_column(cursor, database_name, "admins", "admin_email_lookup", "CHAR(64) NULL")
            _add_column(cursor, database_name, "admins", "admin_name_lookup", "CHAR(64) NULL")
            _drop_index(cursor, database_name, "admins", "admins_email_unique")
            _drop_index(cursor, database_name, "admins", "admins_name_unique")
            cursor.execute(
                "ALTER TABLE admins MODIFY admin_email TEXT NOT NULL, "
                "MODIFY admin_name TEXT NOT NULL"
            )

            cursor.execute("SELECT admin_id, admin_email, admin_name FROM admins")
            for row in cursor.fetchall():
                email = decrypt_value(row["admin_email"], "admin_email", allow_plaintext=True)
                name = decrypt_value(row["admin_name"], "admin_name", allow_plaintext=True)
                cursor.execute(
                    """
                    UPDATE admins
                    SET admin_email = %s, admin_email_lookup = %s,
                        admin_name = %s, admin_name_lookup = %s
                    WHERE admin_id = %s
                    """,
                    (
                        _ciphertext(row["admin_email"], "admin_email"),
                        blind_index(email, "admin_email"),
                        _ciphertext(row["admin_name"], "admin_name"),
                        blind_index(name, "admin_name"),
                        row["admin_id"],
                    ),
                )
                migrated += 1

            _verify_admins(cursor)
            cursor.execute(
                "ALTER TABLE admins MODIFY admin_email_lookup CHAR(64) NOT NULL, "
                "MODIFY admin_name_lookup CHAR(64) NOT NULL"
            )
            _add_index(
                cursor,
                database_name,
                "admins",
                "admins_email_lookup_unique",
                "UNIQUE KEY `admins_email_lookup_unique` (`admin_email_lookup`)",
            )
            _add_index(
                cursor,
                database_name,
                "admins",
                "admins_name_lookup_unique",
                "UNIQUE KEY `admins_name_lookup_unique` (`admin_name_lookup`)",
            )
        connection.commit()
        return migrated
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def main() -> None:
    validate_configuration()
    user_count = migrate_website()
    admin_count = migrate_admins()
    print(f"Data-at-rest migration complete: {user_count} users, {admin_count} admins.")


if __name__ == "__main__":
    main()
