import os

import pymysql
from flask import g
from pymysql.cursors import DictCursor

from .security_utils.data_protection import decrypt_row


class DatabaseHelper:
    def _connect(self):
        return pymysql.connect(
            host=os.environ.get("DB_HOST", "db"),
            port=int(os.environ.get("DB_PORT", "3306")),
            user=os.environ.get("DB_USER", "discussion_app"),
            password=os.environ.get("DB_PASS", ""),
            database=os.environ.get("DB_NAME", "website"),
            cursorclass=DictCursor,
            autocommit=False,
        )

    def get_db(self):
        if "db" not in g:
            g.db = self._connect()
        return g.db

    def close_db(self, error=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def fetch_one(self, sql, params=None):
        with self.get_db().cursor() as cursor:
            cursor.execute(sql, params or ())
            return decrypt_row(cursor.fetchone())

    def fetch_all(self, sql, params=None):
        with self.get_db().cursor() as cursor:
            cursor.execute(sql, params or ())
            return [decrypt_row(row) for row in cursor.fetchall()]

    def execute(self, sql, params=None):
        db = self.get_db()
        with db.cursor() as cursor:
            cursor.execute(sql, params or ())
            db.commit()
            return cursor.lastrowid


db_helper = DatabaseHelper()


def get_db():
    return db_helper.get_db()


def close_db(error=None):
    return db_helper.close_db(error)


def fetch_one(sql, params=None):
    return db_helper.fetch_one(sql, params)


def fetch_all(sql, params=None):
    return db_helper.fetch_all(sql, params)


def execute(sql, params=None):
    return db_helper.execute(sql, params)
