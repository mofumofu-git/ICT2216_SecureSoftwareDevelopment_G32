from ..db import db_helper
from ..models import DashboardStats


class DashboardRepository:
    def get_stats(self):
        site_db = db_helper.get_site_db()
        admin_db = db_helper.get_admin_db()
        return DashboardStats(
            modules=self._count(site_db, "SELECT COUNT(*) AS n FROM modules"),
            topics=self._count(site_db, "SELECT COUNT(*) AS n FROM topics"),
            threads=self._count(site_db, "SELECT COUNT(*) AS n FROM threads"),
            comments=self._count(site_db, "SELECT COUNT(*) AS n FROM comments"),
            users=self._count(site_db, "SELECT COUNT(*) AS n FROM users"),
            moderators=self._count(site_db, "SELECT COUNT(*) AS n FROM users WHERE is_moderator = 1"),
            admins=self._count(admin_db, "SELECT COUNT(*) AS n FROM admins"),
        )

    def _count(self, db, sql):
        return int(db_helper.fetch_one(db, sql)["n"])
