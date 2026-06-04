from flask import current_app, g
import pymysql
from pymysql.cursors import DictCursor


def _connect(database):
    return pymysql.connect(
        host=current_app.config["DB_HOST"],
        port=current_app.config["DB_PORT"],
        user=current_app.config["DB_USER"],
        password=current_app.config["DB_PASS"],
        database=database,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def get_admin_db():
    if "admin_db" not in g:
        g.admin_db = _connect(current_app.config["ADMIN_DB_NAME"])
    return g.admin_db


def get_site_db():
    if "site_db" not in g:
        g.site_db = _connect(current_app.config["SITE_DB_NAME"])
    return g.site_db


def close_db(error=None):
    for key in ("admin_db", "site_db"):
        db = g.pop(key, None)
        if db is not None:
            db.close()


def fetch_one(db, sql, params=None):
    with db.cursor() as cursor:
        cursor.execute(sql, params or ())
        return cursor.fetchone()


def fetch_all(db, sql, params=None):
    with db.cursor() as cursor:
        cursor.execute(sql, params or ())
        return cursor.fetchall()


def execute(db, sql, params=None):
    with db.cursor() as cursor:
        cursor.execute(sql, params or ())
        last_id = cursor.lastrowid
    db.commit()
    return last_id
