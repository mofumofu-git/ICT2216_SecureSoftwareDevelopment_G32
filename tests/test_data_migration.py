from __future__ import annotations

import base64
import secrets
from unittest.mock import Mock

import pytest

from support import project_imports


class MigrationCursor:
    def __init__(self, rows):
        self.rows = rows
        self.results = []
        self.executions = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def execute(self, sql, params=()):
        self.executions.append((" ".join(sql.split()), params))
        if sql.lstrip().startswith("SELECT user_id") or sql.lstrip().startswith(
            "SELECT admin_id"
        ):
            self.results = [dict(row) for row in self.rows]
        else:
            self.results = []

    def fetchall(self):
        return [dict(row) for row in self.results]


class MigrationConnection:
    def __init__(self, rows):
        self.test_cursor = MigrationCursor(rows)
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def cursor(self):
        return self.test_cursor

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def encryption_key(monkeypatch):
    encoded = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")
    monkeypatch.setenv("DATA_ENCRYPTION_KEY", encoded)
    monkeypatch.delenv("DATA_ENCRYPTION_KEY_FILE", raising=False)


def _isolate_schema_helpers(monkeypatch, migration):
    monkeypatch.setattr(migration, "_add_column", Mock())
    monkeypatch.setattr(migration, "_drop_index", Mock())
    monkeypatch.setattr(migration, "_add_index", Mock())


def test_plaintext_user_rows_are_encrypted_and_migration_commits(monkeypatch):
    with project_imports("flask_admin_backend"):
        from app.security_utils import data_migration as migration

        connection = MigrationConnection(
            [
                {
                    "user_id": 7,
                    "user_email": "alice@example.com",
                    "user_name": "Alice",
                    "enrolled_program": "Security",
                    "cohort": "2026",
                }
            ]
        )
        monkeypatch.setattr(migration, "_connect", lambda database: connection)
        monkeypatch.setattr(migration, "_verify_users", Mock())
        _isolate_schema_helpers(monkeypatch, migration)

        assert migration.migrate_website() == 1

        update = next(
            params
            for sql, params in connection.test_cursor.executions
            if sql.startswith("UPDATE users SET")
        )
        assert all(value.startswith("enc:v1:") for value in (update[0], update[2], update[3], update[4]))
        assert len(update[1]) == 64
        assert any(
            sql.startswith("CREATE TABLE IF NOT EXISTS user_login_otps")
            for sql, _ in connection.test_cursor.executions
        )
        assert connection.commits == 1
        assert connection.rollbacks == 0
        assert connection.closed is True


def test_already_encrypted_admin_rows_are_not_encrypted_twice(monkeypatch):
    with project_imports("flask_admin_backend"):
        from app.security_utils import data_migration as migration
        from app.security_utils.data_protection import encrypt_value

        email = encrypt_value("admin@example.com", "admin_email")
        name = encrypt_value("Administrator", "admin_name")
        connection = MigrationConnection(
            [{"admin_id": 1, "admin_email": email, "admin_name": name}]
        )
        monkeypatch.setattr(migration, "_connect", lambda database: connection)
        monkeypatch.setattr(migration, "_verify_admins", Mock())
        _isolate_schema_helpers(monkeypatch, migration)

        assert migration.migrate_admins() == 1
        update = next(
            params
            for sql, params in connection.test_cursor.executions
            if sql.startswith("UPDATE admins SET")
        )
        assert update[0] == email
        assert update[2] == name
        assert any(
            sql.startswith("CREATE TABLE IF NOT EXISTS admin_login_otps")
            for sql, _ in connection.test_cursor.executions
        )
        assert connection.commits == 1


def test_verification_failure_rolls_back_and_closes_connection(monkeypatch):
    with project_imports("flask_admin_backend"):
        from app.security_utils import data_migration as migration
        from app.security_utils.data_protection import DataProtectionError

        connection = MigrationConnection([])
        monkeypatch.setattr(migration, "_connect", lambda database: connection)
        monkeypatch.setattr(
            migration,
            "_verify_users",
            Mock(side_effect=DataProtectionError("verification failed")),
        )
        _isolate_schema_helpers(monkeypatch, migration)

        with pytest.raises(DataProtectionError, match="verification failed"):
            migration.migrate_website()
        assert connection.commits == 0
        assert connection.rollbacks == 1
        assert connection.closed is True
