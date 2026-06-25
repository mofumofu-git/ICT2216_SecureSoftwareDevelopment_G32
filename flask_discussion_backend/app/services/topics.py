from ..dao.topic_repository import TopicRepository
from ..models import Topic
from .modules import module_service


class TopicService:
    def __init__(self, topic_repository=None):
        self.topic_repository = topic_repository or TopicRepository()

    def get_topics(self, module_id, search=None):
        return self.topic_repository.find_many(module_id, search)

    def get_topics_page_data(self, module_id, user_id, search=None):
        module = module_service.get_module(module_id)
        if module is None:
            return "not_found", None
        if not module_service.user_has_module_access(module_id, user_id):
            return "forbidden", None

        return "ok", {
            "module": module,
            "topics": self.get_topics(module_id, search=search),
            "can_create_topic": module_service.is_module_moderator(module_id, user_id),
        }

    def create_topic(self, module_id, user_id, name):
        module = module_service.get_module(module_id)
        if module is None:
            return "not_found"
        if not module_service.user_has_module_access(module_id, user_id):
            return "forbidden"
        if not module_service.is_module_moderator(module_id, user_id):
            return "forbidden"
        if not name or len(name) > 128:
            return "invalid"
        topic = Topic(module_id=module_id, user_id=user_id, name=name)
        return self.topic_repository.insert(topic)

    def get_topic(self, topic_id):
        return self.topic_repository.find_by_id(topic_id)

    def get_topic_for_user(self, topic_id, user_id):
        topic = self.get_topic(topic_id)
        if topic is None:
            return "not_found", None
        if not module_service.user_has_module_access(int(topic["module_id"]), user_id):
            return "forbidden", None
        return "ok", topic

    def update_topic(self, topic_id, user_id, name):
        topic = self.get_topic(topic_id)
        if topic is None:
            return "not_found"
        if not module_service.user_has_module_access(int(topic["module_id"]), user_id):
            return "forbidden"
        if not name or len(name) > 128:
            return "invalid"
        if int(topic["user_id"]) != int(user_id):
            return "forbidden"
        topic.name = name
        self.topic_repository.update(topic)
        return "updated"

    def delete_topic(self, topic_id, actor_id):
        topic = self.get_topic(topic_id)
        if topic is None:
            return "not_found"
        if not module_service.user_has_module_access(int(topic["module_id"]), actor_id):
            return "forbidden"
        is_owner = int(topic["user_id"]) == int(actor_id)
        is_moderator = module_service.is_module_moderator(int(topic["module_id"]), actor_id)
        if not is_owner and not is_moderator:
            return "forbidden"
        self.topic_repository.delete_graph(topic_id)
        return "deleted"


topic_service = TopicService()
