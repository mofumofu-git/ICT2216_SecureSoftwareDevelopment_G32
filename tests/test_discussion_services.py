from __future__ import annotations

import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def clear_app_package() -> None:
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


@contextmanager
def project_imports(project_dir: str):
    project_path = ROOT / project_dir
    clear_app_package()
    sys.path.insert(0, str(project_path))
    try:
        yield
    finally:
        sys.path.remove(str(project_path))
        clear_app_package()


class FakeModuleService:
    def __init__(self, access=None, moderators=None):
        self.access = access or set()
        self.moderators = moderators or set()

    def get_module(self, module_id):
        return {"id": int(module_id), "name": "Secure Software Development"} if int(module_id) == 10 else None

    def user_has_module_access(self, module_id, user_id):
        return (int(module_id), int(user_id)) in self.access

    def is_module_moderator(self, module_id, user_id):
        return (int(module_id), int(user_id)) in self.moderators


class FakeTopicRepository:
    def __init__(self):
        from app.models import Topic

        self.topic = Topic(id=2, module_id=10, user_id=7, name="Original")
        self.inserted_topic = None
        self.updated_topic = None
        self.deleted_topic_id = None

    def find_by_id(self, topic_id):
        return self.topic if int(topic_id) == self.topic.id else None

    def insert(self, topic):
        self.inserted_topic = topic
        return 123

    def update(self, topic):
        self.updated_topic = topic

    def delete_graph(self, topic_id):
        self.deleted_topic_id = topic_id


class FakeThreadRepository:
    def __init__(self):
        from app.models import Thread

        self.thread = Thread(id=5, topic_id=2, module_id=10, author_id=7, title="Original", body="Body")
        self.inserted_thread = None
        self.deleted = None

    def find_by_id(self, thread_id, viewer_id=None):
        return self.thread if thread_id == self.thread.id else None

    def insert(self, thread):
        self.inserted_thread = thread
        return 99

    def update(self, thread):
        self.updated_thread = thread

    def soft_delete_with_reports(self, thread_id, actor_id):
        self.deleted = (thread_id, actor_id)


class FakeUserRepository:
    def __init__(self):
        self.point_awards = []

    def add_points(self, user_id, points):
        self.point_awards.append((user_id, points))


class FakeCommentRepository:
    def __init__(self, current_best=None):
        from app.models import CommentContext

        self.context = CommentContext(comment_id=3, thread_id=5, user_id=8, module_id=10, is_deleted=0)
        self.current_best = current_best
        self.selected_best_answer = None

    def find_context(self, comment_id):
        return self.context if comment_id == self.context.comment_id else None

    def find_best_answer_for_thread(self, thread_id):
        return self.current_best

    def select_best_answer(self, thread_id, comment_id, actor_id, comment_author_id):
        self.selected_best_answer = (thread_id, comment_id, actor_id, comment_author_id)


class FakeReportRepository:
    def __init__(self):
        self.target_exists_value = True
        self.target_context = {"target_id": 5, "module_id": 10}
        self.pending_report_exists_value = False
        self.inserted_report = None
        self.report_target = None
        self.dismissed_report = None

    def target_exists(self, target_type, target_id):
        return self.target_exists_value

    def find_target_context(self, target_type, target_id):
        return self.target_context

    def pending_report_exists(self, target_type, target_id, reporter_id):
        return self.pending_report_exists_value

    def insert_report(self, target_type, target_id, reporter_id, reason):
        self.inserted_report = (target_type, target_id, reporter_id, reason)

    def find_target_for_moderator(self, report_id, moderator_id, target_type=None):
        return self.report_target

    def mark_report_dismissed(self, report, moderator_id):
        self.dismissed_report = (report, moderator_id)


class DiscussionServiceTests(unittest.TestCase):
    def test_student_cannot_create_topic_without_module_moderator_assignment(self):
        with project_imports("flask_discussion_website"):
            from app.services.topics import TopicService

            topic_repository = FakeTopicRepository()
            service = TopicService(topic_repository)

            with patch("app.services.topics.module_service", FakeModuleService(access={(10, 7)})):
                result = service.create_topic(10, 7, "Announcements")

            self.assertEqual(result, "forbidden")
            self.assertIsNone(topic_repository.inserted_topic)

    def test_moderator_can_create_topic_in_assigned_module(self):
        with project_imports("flask_discussion_website"):
            from app.services.topics import TopicService

            topic_repository = FakeTopicRepository()
            service = TopicService(topic_repository)

            with patch(
                "app.services.topics.module_service",
                FakeModuleService(access={(10, 9)}, moderators={(10, 9)}),
            ):
                result = service.create_topic(10, 9, "Announcements")

            self.assertEqual(result, 123)
            self.assertEqual(topic_repository.inserted_topic.module_id, 10)
            self.assertEqual(topic_repository.inserted_topic.user_id, 9)

    def test_topic_update_requires_owner_and_module_access(self):
        with project_imports("flask_discussion_website"):
            from app.services.topics import TopicService

            topic_repository = FakeTopicRepository()
            service = TopicService(topic_repository)

            with patch("app.services.topics.module_service", FakeModuleService()):
                self.assertEqual(service.update_topic(2, 7, "Updated"), "forbidden")

            with patch("app.services.topics.module_service", FakeModuleService(access={(10, 8)})):
                self.assertEqual(service.update_topic(2, 8, "Updated"), "forbidden")

            with patch("app.services.topics.module_service", FakeModuleService(access={(10, 7)})):
                self.assertEqual(service.update_topic(2, 7, "Updated"), "updated")

            self.assertEqual(topic_repository.updated_topic.name, "Updated")

    def test_create_thread_requires_module_access(self):
        with project_imports("flask_discussion_website"):
            from app.services.threads import ThreadService

            thread_repository = FakeThreadRepository()
            user_repository = FakeUserRepository()
            service = ThreadService(thread_repository, user_repository, FakeTopicRepository())

            with patch("app.services.threads.module_service", FakeModuleService()):
                result = service.create_thread(2, 7, "Question", "How does this work?")

            self.assertEqual(result, "forbidden")
            self.assertIsNone(thread_repository.inserted_thread)
            self.assertEqual(user_repository.point_awards, [])

    def test_create_thread_persists_thread_and_awards_one_point(self):
        with project_imports("flask_discussion_website"):
            from app.services.threads import ThreadService

            thread_repository = FakeThreadRepository()
            user_repository = FakeUserRepository()
            service = ThreadService(thread_repository, user_repository, FakeTopicRepository())

            with patch("app.services.threads.module_service", FakeModuleService(access={(10, 7)})):
                result = service.create_thread(2, 7, "Question", "How does this work?")

            self.assertEqual(result, 99)
            self.assertEqual(thread_repository.inserted_thread.topic_id, 2)
            self.assertEqual(thread_repository.inserted_thread.author_id, 7)
            self.assertEqual(thread_repository.inserted_thread.title, "Question")
            self.assertEqual(user_repository.point_awards, [(7, 1)])

    def test_thread_input_validation_rejects_control_characters(self):
        with project_imports("flask_discussion_website"):
            from app.services.threads import ThreadService

            thread_repository = FakeThreadRepository()
            user_repository = FakeUserRepository()
            service = ThreadService(thread_repository, user_repository, FakeTopicRepository())

            with patch("app.services.threads.module_service", FakeModuleService(access={(10, 7)})):
                result = service.create_thread(2, 7, "Bad\x00Title", "Body")

            self.assertEqual(result, "invalid")
            self.assertIsNone(thread_repository.inserted_thread)
            self.assertEqual(user_repository.point_awards, [])

    def test_search_query_length_is_bounded(self):
        with project_imports("flask_discussion_website"):
            from app.security_utils.validation import normalize_search_query

            with self.assertRaisesRegex(ValueError, "Search query"):
                normalize_search_query("x" * 101)

    def test_delete_thread_allows_owner_or_module_moderator_only(self):
        with project_imports("flask_discussion_website"):
            from app.services.threads import ThreadService

            thread_repository = FakeThreadRepository()
            service = ThreadService(thread_repository, FakeUserRepository(), FakeTopicRepository())

            with patch("app.services.threads.module_service", FakeModuleService(access={(10, 9)})):
                self.assertEqual(service.delete_thread(5, 9), "forbidden")

            with patch(
                "app.services.threads.module_service",
                FakeModuleService(access={(10, 9)}, moderators={(11, 9)}),
            ):
                self.assertEqual(service.delete_thread(5, 9), "forbidden")

            with patch(
                "app.services.threads.module_service",
                FakeModuleService(access={(10, 9)}, moderators={(10, 9)}),
            ):
                self.assertEqual(service.delete_thread(5, 9), "deleted")

            self.assertEqual(thread_repository.deleted, (5, 9))

    def test_best_answer_can_only_be_selected_by_thread_owner_once(self):
        with project_imports("flask_discussion_website"):
            from app.models import BestAnswer
            from app.services.comments import CommentService

            thread_repository = FakeThreadRepository()
            comment_repository = FakeCommentRepository()
            service = CommentService(comment_repository, thread_repository, FakeUserRepository())
            module_service = FakeModuleService(access={(10, 7), (10, 9)})

            with patch("app.services.comments.module_service", module_service):
                self.assertEqual(service.select_best_answer(5, 3, 9), "forbidden")
                self.assertEqual(service.select_best_answer(5, 3, 7), "selected")

            self.assertEqual(comment_repository.selected_best_answer, (5, 3, 7, 8))

            comment_repository.current_best = BestAnswer(thread_id=5, comment_id=3, comment_author_id=8)
            with patch("app.services.comments.module_service", module_service):
                self.assertEqual(service.select_best_answer(5, 3, 7), "already_selected")

    def test_report_submission_rejects_duplicates_and_saves_valid_report(self):
        with project_imports("flask_discussion_website"):
            from app.services.reports import ReportService

            repository = FakeReportRepository()
            service = ReportService(repository)

            with patch("app.services.reports.module_service", FakeModuleService()):
                self.assertEqual(service.submit_report("thread", 5, 7, "Spam"), "forbidden")

            repository.pending_report_exists_value = True
            with patch("app.services.reports.module_service", FakeModuleService(access={(10, 7)})):
                self.assertEqual(service.submit_report("thread", 5, 7, "Spam"), "duplicate")

            repository.pending_report_exists_value = False
            with patch("app.services.reports.module_service", FakeModuleService(access={(10, 7)})):
                self.assertEqual(service.submit_report("thread", 5, 7, "Spam"), "created")
            self.assertEqual(repository.inserted_report, ("thread", 5, 7, "Spam"))

    def test_report_dismissal_requires_moderator_target(self):
        with project_imports("flask_discussion_website"):
            from app.services.reports import ReportService

            repository = FakeReportRepository()
            service = ReportService(repository)

            self.assertEqual(service.dismiss_report(1, 3), "not_found")

            repository.report_target = {"report_id": 1, "target_type": "thread", "target_id": 5}
            self.assertEqual(service.dismiss_report(1, 3), "dismissed")
            self.assertEqual(repository.dismissed_report, (repository.report_target, 3))


if __name__ == "__main__":
    unittest.main()
