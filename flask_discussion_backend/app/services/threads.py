from .. import access_control
from ..dao.thread_repository import ThreadRepository
from ..dao.topic_repository import TopicRepository
from ..dao.user_repository import UserRepository
from ..models import Thread
from ..security_utils.validation import normalize_search_query, normalize_text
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
        if not access_control.can_access_module(module_service, topic["module_id"], user_id):
            return "forbidden"
        try:
            title = normalize_text(title, "Thread title", 128)
            body = normalize_text(body, "Thread content", 2048, multiline=True)
        except ValueError:
            return "invalid"

        thread = Thread(topic_id=topic_id, author_id=user_id, title=title, body=body)
        thread_id = self.thread_repository.insert(thread)
        self.user_repository.add_points(user_id, 1)
        return thread_id

    def get_threads(self, topic_id=None, search=None, filter_by="all", sort_by="newest", user_id=None):
        if topic_id is None or user_id is None:
            return []
        topic = self.topic_repository.find_by_id(topic_id)
        if topic is None or not access_control.can_access_module(module_service, topic["module_id"], user_id):
            return []
        search = normalize_search_query(search) if search is not None else None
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
        if not access_control.can_access_module(module_service, thread["module_id"], user_id):
            return "forbidden", None
        return "ok", thread

    def get_thread_page_data(self, thread_id, user_id):
        status, thread = self.get_thread_for_user(thread_id, user_id, viewer_id=user_id)
        if status != "ok":
            return status, None

        return "ok", {
            "thread": thread,
            "can_moderate_thread": access_control.can_moderate_module(module_service, thread["module_id"], user_id),
            "can_select_best_answer": access_control.owns_record(thread, user_id, "author_id"),
        }

    def update_thread(self, thread_id, user_id, title, body):
        thread = self.get_thread(thread_id)
        if thread is None:
            return "not_found"
        try:
            title = normalize_text(title, "Thread title", 128)
            body = normalize_text(body, "Thread content", 2048, multiline=True)
        except ValueError:
            return "invalid"
        if not access_control.can_manage_owned_content(module_service, thread, user_id, "author_id"):
            return "forbidden"
        thread.title = title
        thread.body = body
        self.thread_repository.update(thread)
        return "updated"

    def delete_thread(self, thread_id, actor_id):
        thread = self.get_thread(thread_id)
        if thread is None:
            return "not_found"
        if not access_control.can_delete_content(module_service, thread, actor_id, "author_id"):
            return "forbidden"
        self.thread_repository.soft_delete_with_reports(thread_id, actor_id)
        return "deleted"

    def _truncate(self, value, length):
        return value if len(value) <= length else value[:length].rstrip() + "..."

    def _initial(self, value):
        return (value or "U").strip()[:1].upper() or "U"


thread_service = ThreadService()
