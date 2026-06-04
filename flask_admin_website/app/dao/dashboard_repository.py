from ..db import fetch_one, get_admin_db, get_site_db
from ..models import DashboardStats


def _count(db, sql):
    return int(fetch_one(db, sql)["n"])


def get_stats():
    site_db = get_site_db()
    admin_db = get_admin_db()
    return DashboardStats(
        modules=_count(site_db, "SELECT COUNT(*) AS n FROM modules"),
        topics=_count(site_db, "SELECT COUNT(*) AS n FROM topics"),
        threads=_count(site_db, "SELECT COUNT(*) AS n FROM threads"),
        comments=_count(site_db, "SELECT COUNT(*) AS n FROM comments"),
        users=_count(site_db, "SELECT COUNT(*) AS n FROM users"),
        moderators=_count(site_db, "SELECT COUNT(*) AS n FROM users WHERE is_moderator = 1"),
        admins=_count(admin_db, "SELECT COUNT(*) AS n FROM admins"),
    )
