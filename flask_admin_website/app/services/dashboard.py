from ..dao import dashboard_repository


def get_dashboard_stats():
    return dashboard_repository.get_stats()
