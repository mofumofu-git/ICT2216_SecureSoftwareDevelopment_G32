from .. import access_control
from ..dao.engagement_repository import EngagementRepository
from ..dao.report_repository import ReportRepository
from .modules import module_service


class EngagementService:
    def __init__(self, engagement_repository=None, target_repository=None):
        self.engagement_repository = engagement_repository or EngagementRepository()
        self.target_repository = target_repository or ReportRepository()

    def cast_like(self, target_type, target_id, voter_id):
        if target_type not in {"thread", "comment"}:
            raise ValueError("Invalid vote target.")
        target = self.target_repository.find_target_context(target_type, target_id)
        if target is None:
            return "not_found"
        if not access_control.can_access_module(module_service, target["module_id"], voter_id):
            return "forbidden"
        return self.engagement_repository.toggle_like(target_type, target_id, voter_id)


engagement_service = EngagementService()
