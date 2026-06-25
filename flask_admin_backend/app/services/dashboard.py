from ..dao.dashboard_repository import DashboardRepository


class DashboardService:
    def __init__(self, dashboard_repository=None):
        self.dashboard_repository = dashboard_repository or DashboardRepository()

    def get_dashboard_stats(self):
        return self.dashboard_repository.get_stats()


dashboard_service = DashboardService()
