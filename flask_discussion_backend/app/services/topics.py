from .. import access_control
from ..dao.topic_repository import TopicRepository
from ..models import Topic
from ..security_utils.validation import normalize_search_query, normalize_text
from .modules import module_service


class TopicService:
    def __init__(self, topic_repository=None):
        self.topic_repository = topic_repository or TopicRepository()

    def get_topics(self, module_id, search=None):
        search = normalize_search_query(search) if search is not None else None
        return self.topic_repository.find_many(module_id, search)

    def get_topics_page_data(self, module_id, user_id, search=None):
        module = module_service.get_module(module_id)
        if module is None:
            return "not_found", None
        if not access_control.can_access_module(module_service, module_id, user_id):
            return "forbidden", None

        return "ok", {
            "module": module,
            "topics": self.get_topics(module_id, search=search),
            "can_create_topic": access_control.can_moderate_module(module_service, module_id, user_id),
        }

    def create_topic(self, module_id, user_id, name):
        module = module_service.get_module(module_id)
        if module is None:
            return "not_found"
        if not access_control.can_moderate_module(module_service, module_id, user_id):
            return "forbidden"
        try:
            name = normalize_text(name, "Topic name", 128)
        except ValueError:
            return "invalid"
        topic = Topic(module_id=module_id, user_id=user_id, name=name)
        return self.topic_repository.insert(topic)

    def get_topic(self, topic_id):
        return self.topic_repository.find_by_id(topic_id)

    def get_topic_for_user(self, topic_id, user_id):
        topic = self.get_topic(topic_id)
        if topic is None:
            return "not_found", None
        if not access_control.can_access_module(module_service, topic["module_id"], user_id):
            return "forbidden", None
        return "ok", topic

    def update_topic(self, topic_id, user_id, name):
        topic = self.get_topic(topic_id)
        if topic is None:
            return "not_found"
        try:
            name = normalize_text(name, "Topic name", 128)
        except ValueError:
            return "invalid"
        if not access_control.can_manage_owned_content(module_service, topic, user_id, "user_id"):
            return "forbidden"
        topic.name = name
        self.topic_repository.update(topic)
        return "updated"

    def delete_topic(self, topic_id, actor_id):
        topic = self.get_topic(topic_id)
        if topic is None:
            return "not_found"
        if not access_control.can_delete_content(module_service, topic, actor_id, "user_id"):
            return "forbidden"
        self.topic_repository.delete_graph(topic_id)
        return "deleted"


topic_service = TopicService()
