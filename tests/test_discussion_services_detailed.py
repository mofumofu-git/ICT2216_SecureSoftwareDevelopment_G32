from __future__ import annotations

from unittest.mock import Mock, patch

import pytest

from support import project_imports


def test_module_service_normalizes_search_and_adds_moderator_labels():
    with project_imports("flask_discussion_backend"):
        from app.services.modules import ModuleService

        repository = Mock()
        repository.find_all.return_value = [
            {"moderator_names": "Alice, Bob"},
            {"moderator_names": ""},
        ]
        modules = ModuleService(repository).get_modules("  secure   software ", user_id=7)
        repository.find_all.assert_called_once_with("secure software", 7)
        assert modules[0]["moderator_label"] == "Moderators: Alice, Bob"
        assert modules[1]["moderator_label"] == "No moderators assigned."


def test_module_service_delegates_lookup_and_access_queries():
    with project_imports("flask_discussion_backend"):
        from app.services.modules import ModuleService

        repository = Mock()
        repository.find_by_id.return_value = "module"
        repository.is_module_moderator.return_value = True
        repository.user_has_module_access.return_value = False
        service = ModuleService(repository)
        assert service.get_module(3) == "module"
        assert service.is_module_moderator(3, 9) is True
        assert service.user_has_module_access(3, 9) is False


def test_topic_page_data_distinguishes_missing_forbidden_and_authorized():
    with project_imports("flask_discussion_backend"):
        from app.services.topics import TopicService

        repository = Mock()
        repository.find_many.return_value = ["topic"]
        service = TopicService(repository)
        fake_modules = Mock()

        fake_modules.get_module.return_value = None
        with patch("app.services.topics.module_service", fake_modules):
            assert service.get_topics_page_data(10, 7) == ("not_found", None)

        fake_modules.get_module.return_value = {"id": 10}
        with patch("app.services.topics.module_service", fake_modules), patch(
            "app.services.topics.access_control.can_access_module", return_value=False
        ):
            assert service.get_topics_page_data(10, 7) == ("forbidden", None)

        with patch("app.services.topics.module_service", fake_modules), patch(
            "app.services.topics.access_control.can_access_module", return_value=True
        ), patch("app.services.topics.access_control.can_moderate_module", return_value=True):
            status, data = service.get_topics_page_data(10, 7, "  auth ")
        assert status == "ok"
        assert data == {"module": {"id": 10}, "topics": ["topic"], "can_create_topic": True}
        repository.find_many.assert_called_once_with(10, "auth")


def test_topic_create_validates_authorization_and_normalized_name():
    with project_imports("flask_discussion_backend"):
        from app.services.topics import TopicService

        repository = Mock()
        repository.insert.return_value = 21
        service = TopicService(repository)
        fake_modules = Mock()
        fake_modules.get_module.return_value = None
        with patch("app.services.topics.module_service", fake_modules):
            assert service.create_topic(10, 7, "Topic") == "not_found"

        fake_modules.get_module.return_value = {"id": 10}
        with patch("app.services.topics.module_service", fake_modules), patch(
            "app.services.topics.access_control.can_moderate_module", return_value=False
        ):
            assert service.create_topic(10, 7, "Topic") == "forbidden"

        with patch("app.services.topics.module_service", fake_modules), patch(
            "app.services.topics.access_control.can_moderate_module", return_value=True
        ):
            assert service.create_topic(10, 7, "  Secure   Design ") == 21
            assert service.create_topic(10, 7, "") == "invalid"
        created = repository.insert.call_args_list[0].args[0]
        assert (created.module_id, created.user_id, created.name) == (10, 7, "Secure Design")


def test_topic_read_update_and_delete_authorization_paths():
    with project_imports("flask_discussion_backend"):
        from app.models import Topic
        from app.services.topics import TopicService

        topic = Topic(id=4, module_id=10, user_id=7, name="Old")
        repository = Mock()
        repository.find_by_id.side_effect = lambda topic_id: topic if topic_id == 4 else None
        service = TopicService(repository)
        fake_modules = Mock()

        assert service.get_topic_for_user(99, 7) == ("not_found", None)
        with patch("app.services.topics.module_service", fake_modules), patch(
            "app.services.topics.access_control.can_access_module", return_value=False
        ):
            assert service.get_topic_for_user(4, 7) == ("forbidden", None)
        with patch("app.services.topics.module_service", fake_modules), patch(
            "app.services.topics.access_control.can_access_module", return_value=True
        ):
            assert service.get_topic_for_user(4, 7) == ("ok", topic)

        assert service.update_topic(4, 7, "") == "invalid"
        with patch("app.services.topics.access_control.can_manage_owned_content", return_value=False):
            assert service.update_topic(4, 7, "New") == "forbidden"
        with patch("app.services.topics.access_control.can_manage_owned_content", return_value=True):
            assert service.update_topic(4, 7, " New   Topic ") == "updated"
        assert topic.name == "New Topic"
        repository.update.assert_called_once_with(topic)

        with patch("app.services.topics.access_control.can_delete_content", return_value=False):
            assert service.delete_topic(4, 8) == "forbidden"
        with patch("app.services.topics.access_control.can_delete_content", return_value=True):
            assert service.delete_topic(4, 8) == "deleted"
        repository.delete_graph.assert_called_once_with(4)


def test_thread_list_enrichment_handles_truncation_and_missing_author():
    with project_imports("flask_discussion_backend"):
        from app.services.threads import ThreadService

        repository = Mock()
        repository.find_many.return_value = [
            {"body": "x" * 170, "author": " alice "},
            {"body": None, "author": ""},
        ]
        topics = Mock()
        topics.find_by_id.return_value = {"module_id": 10}
        service = ThreadService(repository, Mock(), topics)
        with patch("app.services.threads.access_control.can_access_module", return_value=True):
            rows = service.get_threads(2, "  query ", "mine", "oldest", 7)
        repository.find_many.assert_called_once_with(2, "query", "mine", "oldest", 7)
        assert rows[0]["body_preview"] == "x" * 160 + "..."
        assert rows[0]["author_initial"] == "A"
        assert rows[1]["body_preview"] == ""
        assert rows[1]["author_initial"] == "U"


def test_thread_create_covers_missing_invalid_forbidden_and_success():
    with project_imports("flask_discussion_backend"):
        from app.services.threads import ThreadService

        threads = Mock()
        threads.insert.return_value = 30
        users = Mock()
        topics = Mock()
        service = ThreadService(threads, users, topics)
        topics.find_by_id.return_value = None
        assert service.create_thread(2, 7, "Title", "Body") == "not_found"

        topics.find_by_id.return_value = {"module_id": 10}
        with patch("app.services.threads.access_control.can_access_module", return_value=False):
            assert service.create_thread(2, 7, "Title", "Body") == "forbidden"
        with patch("app.services.threads.access_control.can_access_module", return_value=True):
            assert service.create_thread(2, 7, "", "Body") == "invalid"
            assert service.create_thread(2, 7, " Title ", " line 1\r\nline 2 ") == 30
        created = threads.insert.call_args.args[0]
        assert (created.topic_id, created.author_id, created.title, created.body) == (
            2,
            7,
            "Title",
            "line 1\nline 2",
        )
        users.add_points.assert_called_once_with(7, 1)


def test_thread_detail_page_update_and_delete_paths():
    with project_imports("flask_discussion_backend"):
        from app.models import Thread
        from app.services.threads import ThreadService

        thread = Thread(id=5, module_id=10, author_id=7, author="alice", title="Old", body="Old body")
        repository = Mock()
        repository.find_by_id.side_effect = lambda thread_id, viewer_id=None: thread if thread_id == 5 else None
        service = ThreadService(repository, Mock(), Mock())
        fake_modules = Mock()
        assert service.get_thread_for_user(99, 7) == ("not_found", None)
        with patch("app.services.threads.module_service", fake_modules), patch(
            "app.services.threads.access_control.can_access_module", return_value=False
        ):
            assert service.get_thread_for_user(5, 7) == ("forbidden", None)
        with patch("app.services.threads.module_service", fake_modules), patch(
            "app.services.threads.access_control.can_access_module", return_value=True
        ), patch("app.services.threads.access_control.can_moderate_module", return_value=True), patch(
            "app.services.threads.access_control.owns_record", return_value=True
        ):
            status, data = service.get_thread_page_data(5, 7)
        assert status == "ok"
        assert data["can_moderate_thread"] is True
        assert data["can_select_best_answer"] is True

        with patch("app.services.threads.access_control.can_manage_owned_content", return_value=False):
            assert service.update_thread(5, 8, "New", "Body") == "forbidden"
        with patch("app.services.threads.access_control.can_manage_owned_content", return_value=True):
            assert service.update_thread(5, 7, " New ", " Updated\rbody ") == "updated"
        assert (thread.title, thread.body) == ("New", "Updated\nbody")
        repository.update.assert_called_once_with(thread)

        with patch("app.services.threads.access_control.can_delete_content", return_value=False):
            assert service.delete_thread(5, 8) == "forbidden"
        with patch("app.services.threads.access_control.can_delete_content", return_value=True):
            assert service.delete_thread(5, 8) == "deleted"
        repository.soft_delete_with_reports.assert_called_once_with(5, 8)


def test_comment_tree_enrichment_preserves_hierarchy_and_masks_deleted_content():
    with project_imports("flask_discussion_backend"):
        from app.models import Comment
        from app.services.comments import CommentService

        rows = [
            Comment(id=1, author="Alice", body="Root"),
            Comment(id=2, author="Bob", body="Reply", reply_comment_id=1, is_best_answer=1),
            Comment(id=3, author="Carol", body="Secret", reply_comment_id=2, is_deleted=1),
            Comment(id=4, author="Dave", body="Orphan", reply_comment_id=999),
        ]
        repository = Mock()
        repository.find_by_thread.return_value = rows
        threads = Mock()
        threads.find_by_id.return_value = {"module_id": 10}
        service = CommentService(repository, threads, Mock())
        with patch("app.services.comments.access_control.can_access_module", return_value=True):
            roots, count = service.get_comments(5, viewer_id=7)
        assert count == 4
        assert [comment.id for comment in roots] == [1, 4]
        assert roots[0].children[0].children[0].author == "[deleted]"
        assert roots[0].children[0].children[0].body == "This comment has been removed"
        assert roots[0].children[0].children[0].comment_class == "comment comment-deleted"
        assert service.has_best_answer(roots) is True
        assert service.has_best_answer([Comment(id=9)]) is False


def test_comment_creation_validates_thread_access_body_and_reply_parent():
    with project_imports("flask_discussion_backend"):
        from app.services.comments import CommentService

        comments = Mock()
        comments.insert.return_value = 51
        comments.belongs_to_thread.return_value = False
        threads = Mock()
        users = Mock()
        service = CommentService(comments, threads, users)
        threads.find_by_id.return_value = None
        assert service.create_comment(5, 7, "Body") == "not_found"
        threads.find_by_id.return_value = {"module_id": 10}
        with patch("app.services.comments.access_control.can_access_module", return_value=False):
            assert service.create_comment(5, 7, "Body") == "forbidden"
        with patch("app.services.comments.access_control.can_access_module", return_value=True):
            assert service.create_comment(5, 7, "") == "invalid"
            assert service.create_comment(5, 7, "Body", reply_to_id=99) == "invalid"
            comments.belongs_to_thread.return_value = True
            assert service.create_comment(5, 7, " line 1\r\nline 2 ", reply_to_id=99) == 51
        created = comments.insert.call_args.args[0]
        assert (created.thread_id, created.user_id, created.body, created.reply_comment_id) == (
            5,
            7,
            "line 1\nline 2",
            99,
        )
        users.add_points.assert_called_once_with(7, 1)


def test_comment_hide_update_and_delete_authorization_paths():
    with project_imports("flask_discussion_backend"):
        from app.models import CommentContext
        from app.services.comments import CommentService

        context = CommentContext(comment_id=3, thread_id=5, user_id=7, module_id=10)
        repository = Mock()
        repository.find_context.return_value = context
        service = CommentService(repository, Mock(), Mock())

        with patch("app.services.comments.access_control.can_moderate_module", return_value=False):
            assert service.hide_comment(3, 8) == "forbidden"
        with patch("app.services.comments.access_control.can_moderate_module", return_value=True):
            assert service.hide_comment(3, 8) == "hidden"
        repository.hide.assert_called_once_with(3)

        assert service.update_comment(3, 7, "") == "invalid"
        context.is_deleted = 1
        assert service.update_comment(3, 7, "New") == "forbidden"
        context.is_deleted = 0
        with patch("app.services.comments.access_control.can_manage_owned_content", return_value=True):
            assert service.update_comment(3, 7, " New body ") == "updated"
        updated = repository.update.call_args.args[0]
        assert (updated.id, updated.body) == (3, "New body")

        with patch("app.services.comments.access_control.can_delete_content", return_value=False):
            assert service.delete_comment(3, 9) == "forbidden"
        with patch("app.services.comments.access_control.can_delete_content", return_value=True):
            assert service.delete_comment(3, 9) == "deleted"
        repository.delete_with_reports.assert_called_once_with(3, 9)


def test_best_answer_selection_rejects_invalid_context_and_existing_selection():
    with project_imports("flask_discussion_backend"):
        from app.models import BestAnswer, CommentContext, Thread
        from app.services.comments import CommentService

        thread = Thread(id=5, module_id=10, author_id=7)
        threads = Mock()
        threads.find_by_id.return_value = thread
        comments = Mock()
        service = CommentService(comments, threads, Mock())
        with patch("app.services.comments.access_control.can_access_module", return_value=True), patch(
            "app.services.comments.access_control.owns_record", return_value=True
        ):
            comments.find_context.return_value = None
            assert service.select_best_answer(5, 3, 7) == "not_found"
            comments.find_context.return_value = CommentContext(
                comment_id=3, thread_id=6, user_id=8, module_id=10
            )
            assert service.select_best_answer(5, 3, 7) == "not_found"
            comments.find_context.return_value.thread_id = 5
            comments.find_best_answer_for_thread.return_value = BestAnswer(thread_id=5, comment_id=2)
            assert service.select_best_answer(5, 3, 7) == "already_selected"
            comments.find_best_answer_for_thread.return_value = None
            assert service.select_best_answer(5, 3, 7) == "selected"
        comments.select_best_answer.assert_called_once_with(5, 3, 7, 8)


def test_report_submission_validates_type_reason_target_access_and_duplicates():
    with project_imports("flask_discussion_backend"):
        from app.services.reports import ReportService

        repository = Mock()
        service = ReportService(repository)
        assert service.submit_report("topic", 1, 7, "Reason") == "invalid"
        assert service.submit_report("thread", 1, 7, "") == "invalid"
        repository.find_target_context.return_value = None
        assert service.submit_report("thread", 1, 7, "Reason") == "not_found"
        repository.find_target_context.return_value = {"module_id": 10}
        with patch("app.services.reports.access_control.can_access_module", return_value=False):
            assert service.submit_report("thread", 1, 7, "Reason") == "forbidden"
        repository.pending_report_exists.return_value = True
        with patch("app.services.reports.access_control.can_access_module", return_value=True):
            assert service.submit_report("thread", 1, 7, "Reason") == "duplicate"
        repository.pending_report_exists.return_value = False
        with patch("app.services.reports.access_control.can_access_module", return_value=True):
            assert service.submit_report("comment", 2, 7, " abusive\r\ncontent ") == "created"
        repository.insert_report.assert_called_once_with("comment", 2, 7, "abusive\ncontent")


def test_report_preparation_and_grouping_builds_nested_view_model():
    with project_imports("flask_discussion_backend"):
        from app.services.reports import ReportService

        repository = Mock()
        repository.find_pending_for_moderator.return_value = [
            {
                "report_id": 1,
                "target_type": "thread",
                "module_id": 10,
                "module_name": "Module",
                "topic_id": 20,
                "topic_name": "Topic",
                "comment_is_deleted": 0,
                "content_preview": "x" * 230,
            },
            {
                "report_id": 2,
                "target_type": "comment",
                "module_id": 10,
                "module_name": "Module",
                "topic_id": 20,
                "topic_name": "Topic",
                "comment_is_deleted": 1,
                "content_preview": "hidden",
            },
        ]
        groups = ReportService(repository).get_report_groups_for_moderator(7)
        assert len(groups) == 1
        assert "_topic_lookup" not in groups[0]
        reports = groups[0]["topics"][0]["reports"]
        assert reports[0]["target_label"] == "Thread"
        assert reports[0]["content_text"] == "x" * 220 + "..."
        assert reports[1]["is_comment"] is True
        assert reports[1]["can_hide_comment"] is False
        assert reports[1]["content_text"] == "[deleted]"


@pytest.mark.parametrize(
    ("method", "expected_repository_method", "expected_status", "target_type"),
    [
        ("hide_reported_comment", "hide_reported_comment", "hidden", "comment"),
        ("delete_reported_comment", "delete_reported_comment", "deleted", "comment"),
        ("delete_reported_thread", "delete_reported_thread", "deleted", "thread"),
    ],
)
def test_report_moderation_actions_validate_target_and_forward_ids(
    method, expected_repository_method, expected_status, target_type
):
    with project_imports("flask_discussion_backend"):
        from app.services.reports import ReportService

        repository = Mock()
        service = ReportService(repository)
        repository.find_target_for_moderator.return_value = None
        assert getattr(service, method)(1, 7) == "not_found"
        repository.find_target_for_moderator.return_value = {"target_type": "wrong", "target_id": 3}
        assert getattr(service, method)(1, 7) == "invalid_target"
        repository.find_target_for_moderator.return_value = {"target_type": target_type, "target_id": "3"}
        assert getattr(service, method)(1, 7) == expected_status
        getattr(repository, expected_repository_method).assert_called_once_with(3, 7)


def test_engagement_service_rejects_invalid_target_and_delegates_valid_vote():
    with project_imports("flask_discussion_backend"):
        from app.services.engagement import EngagementService

        repository = Mock()
        repository.toggle_like.return_value = 1
        targets = Mock()
        targets.find_target_context.return_value = {"module_id": 10}
        service = EngagementService(repository, targets)
        with pytest.raises(ValueError, match="Invalid vote target"):
            service.cast_like("topic", 1, 7)
        with patch("app.services.engagement.access_control.can_access_module", return_value=True):
            assert service.cast_like("thread", 2, 7) == 1
        targets.find_target_context.assert_called_once_with("thread", 2)
        repository.toggle_like.assert_called_once_with("thread", 2, 7)


def test_history_service_formats_previews_and_hidden_comments():
    with project_imports("flask_discussion_backend"):
        from app.services.history import HistoryService

        repository = Mock()
        repository.find_threads_by_user.return_value = [{"body": "x" * 190}]
        repository.find_comments_by_user.return_value = [
            {"body": "visible", "is_deleted": 0},
            {"body": "hidden", "is_deleted": 1},
        ]
        threads, comments = HistoryService(repository).get_user_history(7)
        assert threads[0]["body_preview"] == "x" * 180 + "..."
        assert comments[0]["body_preview"] == "visible"
        assert comments[0]["status_label"] == ""
        assert comments[1]["body_preview"] == "[this comment has been hidden]"
        assert comments[1]["status_label"] == "Hidden"


def test_account_contribution_summary_calculates_each_points_component():
    with project_imports("flask_discussion_backend"):
        from app.services.account import AccountService

        repository = Mock()
        repository.get_contribution_summary.return_value = {
            "thread_count": 2,
            "comment_count": 3,
            "thread_likes": 4,
            "comment_likes": 5,
            "best_answer_count": 2,
        }
        summary = AccountService(repository).get_user_contribution_summary(7)
        assert summary["thread_creation_points"] == 2
        assert summary["comment_creation_points"] == 3
        assert summary["like_points"] == 9
        assert summary["best_answer_points"] == 100
        assert summary["calculated_points"] == 114
        repository.get_contribution_summary.return_value = None
        assert AccountService(repository).get_user_contribution_summary(7) == {}


def test_account_profile_and_password_updates_validate_and_persist():
    with project_imports("flask_discussion_backend"):
        from app.models import User
        from app.security import hash_password, verify_password
        from app.services.account import AccountService

        account = User(
            user_id=7,
            user_name="Old",
            user_email="old@example.com",
            user_password=hash_password("old-password"),
        )
        repository = Mock()
        repository.find_account_by_id.return_value = account
        repository.update_profile.side_effect = lambda user: user
        service = AccountService(repository)
        updated = service.update_user_profile(7, " New   Name ", " NEW@EXAMPLE.COM ", " Security ", " 2026 ")
        assert updated.user_name == "New Name"
        assert updated.user_email == "new@example.com"
        with pytest.raises(ValueError, match="Current password is incorrect"):
            service.change_user_password(7, "wrong", "NewPassword1!", "NewPassword1!")
        repository.find_account_by_id.side_effect = [account, account]
        result = service.change_user_password(7, "old-password", "NewPassword1!", "NewPassword1!")
        password_user = repository.update_password.call_args.args[0]
        assert verify_password(password_user.user_password, "NewPassword1!") is True
        assert result is account


def test_discussion_authentication_rejects_missing_unknown_and_disabled_users():
    with project_imports("flask_discussion_backend"):
        from app.auth.services import AuthService
        from app.models import User
        from app.security import hash_password

        repository = Mock()
        service = AuthService(repository)
        with pytest.raises(ValueError, match="Invalid email or password"):
            service.authenticate_user("", "password")
        repository.find_by_email.return_value = None
        with pytest.raises(ValueError, match="Invalid email or password"):
            service.authenticate_user("missing@example.com", "password")
        repository.find_by_email.return_value = User(
            user_id=6,
            user_email="disabled@example.com",
            user_password=hash_password("password"),
            user_name="Disabled User",
            account_status="disabled",
        )
        with pytest.raises(ValueError, match="disabled"):
            service.authenticate_user("disabled@example.com", "password")
        active = User(
            user_id=7,
            user_email="active@example.com",
            user_password=hash_password("password"),
            user_name="Active User",
            is_moderator=1,
            points_count=12,
            account_status="active",
        )
        repository.find_by_email.return_value = active
        result = service.authenticate_user("active@example.com", "password")
        assert result == {
            "user_id": 7,
            "user_email": "active@example.com",
            "user_name": "Active User",
            "is_moderator": True,
            "points_count": 12,
            "account_status": "active",
        }
        assert "user_password" not in result


def test_discussion_authentication_rejects_incorrect_password():
    with project_imports("flask_discussion_backend"):
        from app.auth.services import AuthService
        from app.models import User
        from app.security import hash_password

        repository = Mock()
        repository.find_by_email.return_value = User(
            user_id=7,
            user_email="user@example.com",
            user_password=hash_password("correct-password"),
            account_status="active",
        )
        with pytest.raises(ValueError, match="Invalid email or password"):
            AuthService(repository).authenticate_user("user@example.com", "wrong-password")


def test_password_reset_rejects_invalid_inputs_and_consumes_valid_token():
    with project_imports("flask_discussion_backend"):
        from app.auth.services import AuthService
        from app.security import hash_password, verify_password

        repository = Mock()
        service = AuthService(repository)
        cases = [
            (("", "password", "password"), "Invalid reset link"),
            (("token", "", ""), "complete all password fields"),
            (("token", "x" * 65, "x" * 65), "64 characters or fewer"),
            (("token", "Password1!", "different"), "do not match"),
        ]
        for arguments, message in cases:
            with pytest.raises(ValueError, match=message):
                service.reset_password(*arguments)
        repository.find_valid_password_reset_token.return_value = None
        with pytest.raises(ValueError, match="invalid or expired"):
            service.reset_password("token", "NewPassword1!", "NewPassword1!")
        repository.find_valid_password_reset_token.return_value = {"user_id": 7, "token_id": 9}
        repository.find_account_by_id.return_value = {"user_password": hash_password("OldPassword1!")}
        assert service.reset_password("token", "NewPassword1!", "NewPassword1!") is None
        updated_user, token_id = repository.update_password_and_use_reset_token.call_args.args
        assert updated_user.user_id == 7
        assert verify_password(updated_user.user_password, "NewPassword1!") is True
        assert token_id == 9


def test_password_reset_rejects_current_password_without_consuming_token():
    with project_imports("flask_discussion_backend"):
        from app.auth.services import AuthService
        from app.security import hash_password

        repository = Mock()
        repository.find_valid_password_reset_token.return_value = {"user_id": 7, "token_id": 9}
        repository.find_account_by_id.return_value = {
            "user_id": 7,
            "user_password": hash_password("CurrentPassword1!"),
        }

        with pytest.raises(ValueError, match="cannot be the same as your current password"):
            AuthService(repository).reset_password(
                "token",
                "CurrentPassword1!",
                "CurrentPassword1!",
            )

        repository.update_password_and_use_reset_token.assert_not_called()


def test_password_reset_status_returns_remaining_time_and_rejects_used_or_expired_token():
    with project_imports("flask_discussion_backend"):
        from app.auth.services import AuthService

        repository = Mock()
        service = AuthService(repository)
        repository.find_valid_password_reset_token.return_value = {
            "user_id": 7,
            "token_id": 9,
            "seconds_remaining": 3592,
        }
        assert service.get_password_reset_status("token") == {"seconds_remaining": 3592}

        repository.find_valid_password_reset_token.return_value = None
        with pytest.raises(ValueError, match="invalid or expired"):
            service.get_password_reset_status("token")


def test_password_reset_rejects_password_shorter_than_normal_policy():
    with project_imports("flask_discussion_backend"):
        from app.auth.services import AuthService

        repository = Mock()
        repository.find_valid_password_reset_token.return_value = {"user_id": 7, "token_id": 9}
        with pytest.raises(ValueError, match="at least 8"):
            AuthService(repository).reset_password("token", "short", "short")


def test_password_reset_for_unknown_or_disabled_user_does_not_create_token():
    with project_imports("flask_discussion_backend"):
        from app.auth.services import AuthService

        repository = Mock()
        service = AuthService(repository)
        repository.find_by_email.return_value = None
        with patch.object(service, "_validate_email_settings"), patch.object(service, "_send_reset_email"):
            assert service.create_password_reset("missing@example.com", "https://site/") is False
        repository.find_by_email.return_value = {"account_status": "disabled"}
        with patch.object(service, "_validate_email_settings"), patch.object(service, "_send_reset_email"):
            assert service.create_password_reset("disabled@example.com", "https://site/") is False
        repository.create_password_reset_token.assert_not_called()
