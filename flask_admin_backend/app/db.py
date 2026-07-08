import os

import pymysql
from flask import g
from pymysql.cursors import DictCursor

from .security_utils.data_protection import decrypt_row


class DatabaseHelper:
    def _connect(self, database):
        return pymysql.connect(
            host=os.environ.get("DB_HOST", "db"),
            port=int(os.environ.get("DB_PORT", "3306")),
            user=os.environ.get("DB_USER", "admin_app"),
            password=os.environ.get("DB_PASS", ""),
            database=database,
            cursorclass=DictCursor,
            autocommit=False,
        )

    def get_admin_db(self):
        if "admin_db" not in g:
            g.admin_db = self._connect(os.environ.get("ADMIN_DB_NAME", "admin"))
        return g.admin_db

    def get_site_db(self):
        if "site_db" not in g:
            g.site_db = self._connect(os.environ.get("SITE_DB_NAME", "website"))
        return g.site_db

    def close_db(self, error=None):
        for key in ("admin_db", "site_db"):
            db = g.pop(key, None)
            if db is not None:
                db.close()

    def fetch_one(self, db, sql, params=None):
        with db.cursor() as cursor:
            cursor.execute(sql, params or ())
            return decrypt_row(cursor.fetchone())

    def fetch_all(self, db, sql, params=None):
        with db.cursor() as cursor:
            cursor.execute(sql, params or ())
            return [decrypt_row(row) for row in cursor.fetchall()]

    def execute(self, db, sql, params=None):
        with db.cursor() as cursor:
            cursor.execute(sql, params or ())
            db.commit()
            return cursor.lastrowid


db_helper = DatabaseHelper()


def get_admin_db():
    return db_helper.get_admin_db()


def get_site_db():
    return db_helper.get_site_db()


def close_db(error=None):
    return db_helper.close_db(error)


def fetch_one(db, sql, params=None):
    return db_helper.fetch_one(db, sql, params)


def fetch_all(db, sql, params=None):
    return db_helper.fetch_all(db, sql, params)


def execute(db, sql, params=None):
    return db_helper.execute(db, sql, params)
