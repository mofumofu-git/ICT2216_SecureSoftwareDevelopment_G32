from ..dao.thread_repository import ThreadRepository
from ..dao.topic_repository import TopicRepository
from ..dao.user_repository import UserRepository
from ..models import Thread
from .modules import module_service


class ThreadService:
    def __init__(self, thread_repository=None, user_repository=None, topic_repository=None):
        self.thread_repository = thread_repository or ThreadRepository()
        self.user_repository = user_repository or UserRepository()
        self.topic_repository = topic_repository or TopicRepository()

    def create_thread(self, topic_id, user_id, title, body):
        topic = self.topic_repository.find_by_id(topic_id)
        if topic is None:
            return "not_found"
        if not module_service.user_has_module_access(int(topic["module_id"]), user_id):
            return "forbidden"
        if not title or len(title) > 128 or not body or len(body) > 2048:
            return "invalid"

        thread = Thread(topic_id=topic_id, author_id=user_id, title=title, body=body)
        thread_id = self.thread_repository.insert(thread)
        self.user_repository.add_points(user_id, 1)
        return thread_id

    def get_threads(self, topic_id=None, search=None, filter_by="all", sort_by="newest", user_id=None):
        rows = self.thread_repository.find_many(topic_id, search, filter_by, sort_by, user_id)
        for row in rows:
            row["body_preview"] = self._truncate(row["body"] or "", 160)
            row["author_initial"] = self._initial(row["author"])
        return rows

    def get_thread(self, thread_id, viewer_id=None):
        thread = self.thread_repository.find_by_id(thread_id, viewer_id)
        if thread is not None:
            thread["author_initial"] = self._initial(thread["author"])
        return thread

    def get_thread_for_user(self, thread_id, user_id, viewer_id=None):
        thread = self.get_thread(thread_id, viewer_id=viewer_id)
        if thread is None:
            return "not_found", None
        if not module_service.user_has_module_access(int(thread["module_id"]), user_id):
            return "forbidden", None
        return "ok", thread

    def get_thread_page_data(self, thread_id, user_id):
        status, thread = self.get_thread_for_user(thread_id, user_id, viewer_id=user_id)
        if status != "ok":
            return status, None

        return "ok", {
            "thread": thread,
            "can_moderate_thread": module_service.is_module_moderator(int(thread["module_id"]), user_id),
            "can_select_best_answer": int(thread["author_id"]) == int(user_id),
        }

    def update_thread(self, thread_id, user_id, title, body):
        thread = self.get_thread(thread_id)
        if thread is None:
            return "not_found"
        if not module_service.user_has_module_access(int(thread["module_id"]), user_id):
            return "forbidden"
        if not title or len(title) > 128 or not body or len(body) > 2048:
            return "invalid"
        if int(thread["author_id"]) != int(user_id):
            return "forbidden"
        thread.title = title
        thread.body = body
        self.thread_repository.update(thread)
        return "updated"

    def delete_thread(self, thread_id, actor_id):
        thread = self.get_thread(thread_id)
        if thread is None:
            return "not_found"
        if not module_service.user_has_module_access(int(thread["module_id"]), actor_id):
            return "forbidden"
        is_owner = int(thread["author_id"]) == int(actor_id)
        is_moderator = module_service.is_module_moderator(int(thread["module_id"]), actor_id)
        if not is_owner and not is_moderator:
            return "forbidden"
        self.thread_repository.soft_delete_with_reports(thread_id, actor_id)
        return "deleted"

    def _truncate(self, value, length):
        return value if len(value) <= length else value[:length].rstrip() + "..."

    def _initial(self, value):
        return (value or "U").strip()[:1].upper() or "U"


thread_service = ThreadService()
