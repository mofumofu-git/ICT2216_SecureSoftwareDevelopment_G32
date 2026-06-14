from ..dao.history_repository import HistoryRepository


class HistoryService:
    def __init__(self, history_repository=None):
        self.history_repository = history_repository or HistoryRepository()

    def get_user_history(self, user_id):
        threads = self.history_repository.find_threads_by_user(user_id)
        comments = self.history_repository.find_comments_by_user(user_id)

        for thread in threads:
            thread["body_preview"] = self._truncate(thread["body"] or "", 180)

        for comment in comments:
            comment["is_deleted"] = bool(comment["is_deleted"])
            comment["body_preview"] = (
                "[this comment has been hidden]"
                if comment["is_deleted"]
                else self._truncate(comment["body"] or "", 180)
            )
            comment["status_label"] = "Hidden" if comment["is_deleted"] else ""

        return threads, comments

    def _truncate(self, value, length):
        return value if len(value) <= length else value[:length].rstrip() + "..."


history_service = HistoryService()
