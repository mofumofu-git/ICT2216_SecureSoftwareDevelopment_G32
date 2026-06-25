from ..dao.engagement_repository import EngagementRepository


class EngagementService:
    def __init__(self, engagement_repository=None):
        self.engagement_repository = engagement_repository or EngagementRepository()

    def cast_like(self, target_type, target_id, voter_id):
        if target_type not in {"thread", "comment"}:
            raise ValueError("Invalid vote target.")
        return self.engagement_repository.toggle_like(target_type, target_id, voter_id)


engagement_service = EngagementService()
