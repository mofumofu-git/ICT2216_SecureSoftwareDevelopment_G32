from __future__ import annotations

from unittest.mock import Mock, patch

import pytest

from support import project_imports


def compact_sql(value):
    return " ".join(value.split())


class ScriptedCursor:
    """Cursor that associates one scripted result with each execute call."""

    def __init__(self, results=(), fail_at=None):
        self.results = list(results)
        self.fail_at = fail_at
        self.executions = []
        self.current = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def execute(self, sql, params=()):
        self.executions.append((compact_sql(sql), params))
        if self.fail_at is not None and len(self.executions) == self.fail_at:
            raise RuntimeError("database failure")
        self.current = self.results.pop(0) if self.results else None

    def fetchone(self):
        return self.current

    def fetchall(self):
        return self.current or []


class TransactionDB:
    def __init__(self, results=(), fail_at=None):
        self.test_cursor = ScriptedCursor(results, fail_at)
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return self.test_cursor

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def test_admin_repository_maps_records_checks_duplicates_and_updates_fields():
    with project_imports("flask_admin_backend"):
        from app.dao.admin_repository import AdminRepository

        helper = Mock()
        helper.get_admin_db.return_value = "admin-db"
        helper.fetch_one.side_effect = [
            {"admin_id": "4", "admin_email": "a@example.com", "admin_password": "hash", "admin_name": "A"},
            None,
            {"admin_id": 8},
            None,
        ]
        helper.execute.side_effect = [1, 1]
        with patch("app.dao.admin_repository.db_helper", helper), patch(
            "app.dao.admin_repository.encrypt_value",
            side_effect=lambda value, field: f"enc:{field}:{value}",
        ), patch(
            "app.dao.admin_repository.blind_index",
            side_effect=lambda value, field: f"idx:{field}:{value.casefold()}",
        ):
            repository = AdminRepository()
            admin = repository.find_by_email("A@example.com")
            assert (admin.admin_id, admin.admin_email, admin.admin_password, admin.admin_name) == (
                4,
                "a@example.com",
                "hash",
                "A",
            )
            assert repository.find_by_id(99) is None
            assert repository.email_exists_for_other_admin("used@example.com", 4) is True
            assert repository.name_exists_for_other_admin("Unique", 4) is False
            admin.admin_name = "Updated"
            admin.admin_password = "new-hash"
            assert repository.update_profile(admin) == 1
            assert repository.update_password(admin) == 1

        assert helper.fetch_one.call_args_list[0].args[2] == (
            "idx:admin_email:a@example.com",
        )
        assert helper.fetch_one.call_args_list[2].args[2] == (
            "idx:admin_email:used@example.com",
            4,
        )
        assert helper.execute.call_args_list[0].args[2] == (
            "enc:admin_name:Updated",
            "idx:admin_name:updated",
            "enc:admin_email:a@example.com",
            "idx:admin_email:a@example.com",
            4,
        )
        assert helper.execute.call_args_list[1].args[2] == ("new-hash", 4)


def test_admin_dashboard_repository_counts_each_database_table():
    with project_imports("flask_admin_backend"):
        from app.dao.dashboard_repository import DashboardRepository

        helper = Mock()
        helper.get_site_db.return_value = "site-db"
        helper.get_admin_db.return_value = "admin-db"
        helper.fetch_one.side_effect = [{"n": str(value)} for value in range(1, 8)]
        with patch("app.dao.dashboard_repository.db_helper", helper):
            stats = DashboardRepository().get_stats()
        assert (stats.modules, stats.topics, stats.threads, stats.comments) == (1, 2, 3, 4)
        assert (stats.users, stats.moderators, stats.admins) == (5, 6, 7)
        assert helper.fetch_one.call_args_list[-1].args[0] == "admin-db"


def test_admin_user_repository_reads_filters_converts_and_persists_users():
    with project_imports("flask_admin_backend"):
        from app.dao.user_repository import UserRepository
        from app.models import User

        row = {
            "user_id": "7",
            "user_name": "Alice",
            "user_email": "alice@example.com",
            "is_moderator": 1,
            "account_status": "active",
            "enrolled_program": "Security",
            "cohort": "2026",
        }
        helper = Mock()
        helper.get_site_db.return_value = "site-db"
        helper.fetch_all.side_effect = [[row], [row], [row]]
        helper.fetch_one.side_effect = [row, {"user_id": 7}, None]
        helper.execute.side_effect = [11, 1, 1]
        with patch("app.dao.user_repository.db_helper", helper), patch(
            "app.dao.user_repository.encrypt_value",
            side_effect=lambda value, field: f"enc:{field}:{value}",
        ), patch(
            "app.dao.user_repository.blind_index",
            side_effect=lambda value, field: f"idx:{field}:{value.casefold()}",
        ):
            repository = UserRepository()
            assert repository.find_all()[0].user_id == 7
            assert repository.find_by_role(True)[0].is_moderator is True
            assert repository.find_moderators()[0].user_name == "Alice"
            assert repository.find_by_id(7).user_email == "alice@example.com"
            assert repository.email_exists("alice@example.com") is True
            assert repository.email_exists("new@example.com", exclude_user_id=7) is False
            user = User(7, "Updated", "updated@example.com", "hash", False, "disabled", "CS", "2027")
            assert repository.insert_user(user) == 11
            assert repository.update_user_details(user) == 1
            assert repository.update_account_status(user) == 1

        assert helper.fetch_all.call_args_list[1].args[2] == (1,)
        assert "user_id <> %s" in helper.fetch_one.call_args_list[-1].args[1]
        insert_params = helper.execute.call_args_list[0].args[2]
        assert insert_params == (
            "enc:user_email:updated@example.com",
            "idx:user_email:updated@example.com",
            "hash",
            "enc:user_name:Updated",
            0,
            "disabled",
            "enc:user_program:CS",
            "enc:user_cohort:2027",
        )


@pytest.mark.parametrize("moderator", [True, False])
def test_admin_user_role_update_commits_and_removes_assignments_only_for_students(moderator):
    with project_imports("flask_admin_backend"):
        from app.dao.user_repository import UserRepository
        from app.models import User

        database = TransactionDB()
        helper = Mock(get_site_db=Mock(return_value=database))
        with patch("app.dao.user_repository.db_helper", helper):
            UserRepository().update_moderator_status(User(9, "User", is_moderator=moderator))
        assert database.commits == 1
        assert database.rollbacks == 0
        assert database.test_cursor.executions[0][1] == (1 if moderator else 0, 9)
        assert len(database.test_cursor.executions) == (1 if moderator else 2)


def test_admin_user_graph_collection_deduplicates_ids_and_deletion_rolls_back_on_failure():
    with project_imports("flask_admin_backend"):
        from app.dao.user_repository import UserRepository

        collect_db = TransactionDB(
            results=[
                [{"topic_id": "3"}],
                [{"thread_id": "10"}],
                [{"thread_id": "11"}, {"thread_id": "10"}],
                [{"comment_id": "20"}],
                [{"comment_id": "21"}],
            ]
        )
        helper = Mock(get_site_db=Mock(return_value=collect_db))
        with patch("app.dao.user_repository.db_helper", helper):
            graph = UserRepository().collect_user_delete_graph(7)
        assert graph == ([10, 11], [20], [21])
        assert "IN (%s)" in collect_db.test_cursor.executions[2][0]

        delete_db = TransactionDB(fail_at=2)
        helper.get_site_db.return_value = delete_db
        with patch("app.dao.user_repository.db_helper", helper), pytest.raises(RuntimeError, match="database failure"):
            UserRepository().delete_user_graph(7, [10], [20], [21])
        assert delete_db.commits == 0
        assert delete_db.rollbacks == 1


def test_admin_module_repository_maps_queries_assignments_and_program_options():
    with project_imports("flask_admin_backend"):
        from app.dao.module_repository import ModuleRepository

        module_row = {
            "module_id": "2",
            "module_code": "ICT2002",
            "module_name": "Testing",
            "module_description": "Detailed",
            "topic_count": "3",
            "thread_count": "4",
        }
        helper = Mock()
        helper.get_site_db.return_value = "site-db"
        helper.fetch_all.side_effect = [
            [module_row],
            [{"module_id": "2", "user_id": "7", "user_name": "Mod"}],
            [{"module_id": "2", "user_id": "8", "user_name": "Student"}],
            [{"module_id": "2", "program_name": "Security"}],
            [{"program_name": "Security"}, {"program_name": "Software"}],
            [{"module_id": 2}],
        ]
        helper.fetch_one.return_value = module_row
        with patch("app.dao.module_repository.db_helper", helper):
            repository = ModuleRepository()
            assert repository.find_all_with_counts()[0].thread_count == 4
            assert repository.find_by_id(2).module_code == "ICT2002"
            assert repository.find_assignments()[0].user_id == 7
            assert repository.find_access_assignments()[0].user_name == "Student"
            assert repository.find_program_assignments() == [(2, "Security")]
            assert repository.find_program_options() == ["Security", "Software"]
            assert repository.module_code_exists("ICT2002", exclude_module_id=2) is True
        assert helper.fetch_all.call_args_list[-1].args[2] == ("ICT2002", 2)


@pytest.mark.parametrize(
    ("method_name", "records", "delete_table", "insert_table"),
    [
        ("replace_programs", ["Security", "Software"], "module_program", "module_program"),
        ("replace_moderators", None, "module_moderator", "module_moderator"),
        ("replace_access_users", None, "user_module", "user_module"),
    ],
)
def test_admin_module_replacement_transactions_commit_all_assignments(method_name, records, delete_table, insert_table):
    with project_imports("flask_admin_backend"):
        from app.dao.module_repository import ModuleRepository
        from app.models import ModuleAssignment

        database = TransactionDB()
        helper = Mock(get_site_db=Mock(return_value=database))
        values = records or [ModuleAssignment(2, 7, "A"), ModuleAssignment(2, 8, "B")]
        with patch("app.dao.module_repository.db_helper", helper):
            getattr(ModuleRepository(), method_name)(2, values)
        assert database.commits == 1
        assert delete_table in database.test_cursor.executions[0][0]
        assert len(database.test_cursor.executions) == 3
        assert all(insert_table in sql for sql, _ in database.test_cursor.executions[1:])


def test_admin_module_delete_graph_collects_dependencies_and_commits_deletion_order():
    with project_imports("flask_admin_backend"):
        from app.dao.module_repository import ModuleRepository

        database = TransactionDB(results=[[{"thread_id": "10"}], [{"comment_id": "20"}]])
        helper = Mock(get_site_db=Mock(return_value=database))
        with patch("app.dao.module_repository.db_helper", helper):
            repository = ModuleRepository()
            assert repository.collect_module_delete_graph(2) == ([10], [20])

        delete_db = TransactionDB()
        helper.get_site_db.return_value = delete_db
        with patch("app.dao.module_repository.db_helper", helper):
            repository.delete_module_graph(2, [10], [20])
        assert delete_db.commits == 1
        sql = [statement for statement, _ in delete_db.test_cursor.executions]
        assert sql[-1] == "DELETE FROM modules WHERE module_id = %s"
        assert sql.index("DELETE FROM topics WHERE module_id = %s") < len(sql) - 1


def test_discussion_module_repository_builds_search_access_queries_and_fallbacks():
    with project_imports("flask_discussion_backend"):
        from app.dao.module_repository import ModuleRepository

        row = {"id": 2, "module_code": "ICT2", "module_name": "Test", "name": "ICT2 Test"}
        helper = Mock()
        helper.fetch_all.return_value = [row]
        helper.fetch_one.side_effect = [
            {"enrolled_program": "Security"},
            row,
            None,
            {"enrolled_program": "Security"},
            None,
            None,
            {"ok": 1},
        ]
        with patch("app.dao.module_repository.db_helper", helper):
            repository = ModuleRepository()
            modules = repository.find_all(search="50%", user_id=7)
            assert modules[0].id == 2
            assert repository.find_by_id(2).module_name == "Test"
            assert repository.is_module_moderator(2, 7) is False
            assert repository.user_has_module_access(2, 7) is True

        query, params = helper.fetch_all.call_args.args
        assert "user_module" in query and "module_program" in query and "LIKE %s" in query
        assert params == (7, 7, "Security", "%50\\%%")


def test_discussion_topic_repository_crud_and_graph_deletion():
    with project_imports("flask_discussion_backend"):
        from app.dao.topic_repository import TopicRepository
        from app.models import Topic

        helper = Mock()
        helper.fetch_all.return_value = [{"id": 3, "name": "Topic"}]
        helper.fetch_one.return_value = {"id": 3, "name": "Topic", "module_id": 2}
        helper.execute.side_effect = [3, 1]
        with patch("app.dao.topic_repository.db_helper", helper):
            repository = TopicRepository()
            assert repository.find_many(2, "100%")[0].name == "Topic"
            assert repository.insert(Topic(module_id=2, user_id=7, name="New")) == 3
            topic = repository.find_by_id(3)
            topic.name = "Updated"
            assert repository.update(topic) == 1
        assert helper.fetch_all.call_args.args[1] == (2, "%100\\%%")

        database = TransactionDB(results=[[{"thread_id": "10"}], [{"comment_id": "20"}]])
        helper = Mock(get_db=Mock(return_value=database))
        with patch("app.dao.topic_repository.db_helper", helper):
            TopicRepository().delete_graph(3)
        assert database.commits == 1
        assert database.test_cursor.executions[-1] == ("DELETE FROM topics WHERE topic_id = %s", (3,))


def test_discussion_thread_repository_filters_sorts_crud_and_soft_delete_transaction():
    with project_imports("flask_discussion_backend"):
        from app.dao.thread_repository import ThreadRepository
        from app.models import Thread

        helper = Mock()
        helper.fetch_all.return_value = [{"id": 10, "title": "Thread", "body": "Body"}]
        helper.fetch_one.return_value = {"id": 10, "title": "Thread", "body": "Body", "topic_id": 3}
        helper.execute.side_effect = [10, 1]
        with patch("app.dao.thread_repository.db_helper", helper):
            repository = ThreadRepository()
            assert repository.insert(Thread(topic_id=3, author_id=7, title="T", body="B")) == 10
            rows = repository.find_many(3, "term", "mine", "most_liked", 7)
            assert rows[0].title == "Thread"
            assert repository.find_by_id(10).topic_id == 3
            assert repository.update(Thread(id=10, title="U", body="Updated")) == 1
        query, params = helper.fetch_all.call_args.args
        assert "t.user_id = %s" in query and "likes_count DESC" in query
        assert params == (3, "%term%", "%term%", 7)
        assert helper.fetch_one.call_args.args[1] == (0, 0, 10)

        database = TransactionDB()
        helper = Mock(get_db=Mock(return_value=database))
        with patch("app.dao.thread_repository.db_helper", helper):
            ThreadRepository().soft_delete_with_reports(10, 7)
        assert database.commits == 1
        assert len(database.test_cursor.executions) == 5
        assert database.test_cursor.executions[-1][1] == (10,)


def test_discussion_comment_repository_crud_best_answer_and_recursive_delete():
    with project_imports("flask_discussion_backend"):
        from app.dao.comment_repository import CommentRepository
        from app.models import Comment

        helper = Mock()
        helper.fetch_all.return_value = [{"id": 20, "thread_id": 10, "body": "Reply"}]
        helper.fetch_one.side_effect = [
            {"ok": 1},
            {"comment_id": 20, "thread_id": 10, "user_id": 8, "module_id": 2},
            {"thread_id": 10, "comment_id": 20, "comment_author_id": 8},
        ]
        helper.execute.side_effect = [20, 1, 1, 1]
        with patch("app.dao.comment_repository.db_helper", helper):
            repository = CommentRepository()
            assert repository.find_by_thread(10, 7)[0].body == "Reply"
            assert repository.insert(Comment(thread_id=10, user_id=8, body="New")) == 20
            assert repository.belongs_to_thread(20, 10) is True
            assert repository.find_context(20).module_id == 2
            assert repository.find_best_answer_for_thread(10).comment_author_id == 8
            repository.hide(20)
            assert repository.update(Comment(id=20, body="Edited")) == 1
        assert helper.fetch_all.call_args.args[1] == (7, 7, 10)

        award_db = TransactionDB()
        helper = Mock(get_db=Mock(return_value=award_db))
        with patch("app.dao.comment_repository.db_helper", helper):
            CommentRepository().select_best_answer(10, 20, 7, 8)
        assert award_db.commits == 1
        assert len(award_db.test_cursor.executions) == 2

        delete_db = TransactionDB(results=[[{"comment_id": 21}, {"comment_id": 22}], [], []])
        helper.get_db.return_value = delete_db
        with patch("app.dao.comment_repository.db_helper", helper):
            CommentRepository().delete_with_reports(20, 7)
        deleted_ids = [params for sql, params in delete_db.test_cursor.executions if sql == "DELETE FROM comments WHERE comment_id = %s"]
        assert deleted_ids == [(21,), (22,), (20,)]
        assert delete_db.commits == 1


def test_discussion_report_repository_validates_targets_maps_reports_and_forwards_actions():
    with project_imports("flask_discussion_backend"):
        from app.dao.report_repository import ReportRepository
        from app.models import Report

        helper = Mock()
        helper.fetch_one.side_effect = [
            {"ok": 1},
            {"target_id": 10, "module_id": 2},
            {"target_id": 20, "module_id": 2},
            {"report_id": 1},
            {"report_id": 1, "target_type": "thread", "target_id": 10, "module_id": 2},
        ]
        helper.fetch_all.return_value = [{"report_id": 1, "target_type": "thread", "target_id": 10}]
        helper.execute.side_effect = [1, 1]
        comments = Mock()
        with patch("app.dao.report_repository.db_helper", helper):
            repository = ReportRepository(comments)
            assert repository.target_exists("thread", 10) is True
            assert repository.find_target_context("thread", 10)["module_id"] == 2
            assert repository.find_target_context("comment", 20)["target_id"] == 20
            assert repository.find_target_context("invalid", 1) is None
            assert repository.pending_report_exists("comment", 20, 7) is True
            assert repository.insert_report("thread", 10, 7, "Reason") == 1
            assert repository.find_pending_for_moderator(9)[0].target_type == "thread"
            assert repository.find_target_for_moderator(1, 9, "thread").target_id == 10
            repository.delete_reported_comment(20, 9)
            assert repository.mark_report_dismissed(Report(report_id=1, target_type="thread"), 9) == 1
            with pytest.raises(ValueError, match="Invalid report target"):
                repository.target_exists("topic", 1)
        comments.delete_with_reports.assert_called_once_with(20, 9)
        assert "thread_reports" in helper.execute.call_args_list[-1].args[0]


@pytest.mark.parametrize("method_name", ["hide_reported_comment", "delete_reported_thread"])
def test_discussion_report_moderation_transactions_commit(method_name):
    with project_imports("flask_discussion_backend"):
        from app.dao.report_repository import ReportRepository

        database = TransactionDB()
        helper = Mock(get_db=Mock(return_value=database))
        with patch("app.dao.report_repository.db_helper", helper):
            getattr(ReportRepository(), method_name)(20, 9)
        assert database.commits == 1
        assert database.rollbacks == 0
        assert len(database.test_cursor.executions) >= 3


def test_discussion_user_and_history_repositories_map_records_and_write_expected_parameters():
    with project_imports("flask_discussion_backend"):
        from app.dao.history_repository import HistoryRepository
        from app.dao.user_repository import UserRepository
        from app.models import User

        helper = Mock()
        helper.fetch_one.side_effect = [
            {"user_id": 7, "user_email": "u@example.com", "user_name": "User"},
            {"user_id": 7, "user_email": "u@example.com", "user_name": "User"},
            {"thread_count": 1, "comment_count": 2},
            {"points_count": 5},
            {"points_count": 5, "account_status": "active", "is_moderator": 1},
            {"token_id": 3, "user_id": 7},
        ]
        helper.execute.side_effect = range(1, 10)
        with patch("app.dao.user_repository.db_helper", helper):
            repository = UserRepository()
            assert repository.find_by_email("u@example.com").user_id == 7
            assert repository.find_account_by_id(7).user_name == "User"
            assert repository.get_contribution_summary(7).comment_count == 2
            user = User(user_id=7, user_email="u@example.com", user_password="hash", user_name="User")
            repository.insert_user(user)
            repository.update_profile(user)
            repository.update_password(user)
            assert repository.find_points_by_id(7).points_count == 5
            assert repository.find_session_status_by_id(7).is_moderator == 1
            repository.add_points(7, -1)
            repository.create_password_reset_token(7, "token-hash", "expiry")
            assert repository.find_valid_password_reset_token("token-hash").token_id == 3
            repository.mark_password_reset_token_used(3)

        helper.fetch_all.side_effect = [
            [{"id": 10, "title": "Thread"}],
            [{"id": 20, "body": "Comment"}],
        ]
        with patch("app.dao.history_repository.db_helper", helper):
            threads = HistoryRepository().find_threads_by_user(7)
            comments = HistoryRepository().find_comments_by_user(7)
        assert threads[0].title == "Thread" and comments[0].body == "Comment"
        assert helper.fetch_all.call_args_list[-1].args[1] == (7,)


def test_discussion_password_reset_transaction_commits_or_rolls_back_atomically():
    with project_imports("flask_discussion_backend"):
        from app.dao.user_repository import UserRepository
        from app.models import User

        database = TransactionDB()
        helper = Mock(get_db=Mock(return_value=database))
        with patch("app.dao.user_repository.db_helper", helper):
            UserRepository().update_password_and_use_reset_token(User(user_id=7, user_password="hash"), 3)
        assert database.commits == 1
        assert [params for _, params in database.test_cursor.executions] == [("hash", 7), (3,)]

        failed = TransactionDB(fail_at=2)
        helper.get_db.return_value = failed
        with patch("app.dao.user_repository.db_helper", helper), pytest.raises(RuntimeError):
            UserRepository().update_password_and_use_reset_token(User(user_id=7, user_password="hash"), 3)
        assert failed.commits == 0 and failed.rollbacks == 1


@pytest.mark.parametrize(
    ("target_type", "existing_like", "expected", "mutation", "delta"),
    [
        ("thread", None, "liked", "INSERT INTO thread_likes", 1),
        ("comment", {"exists": 1}, "removed", "DELETE FROM comment_likes", -1),
    ],
)
def test_discussion_engagement_toggle_like_updates_vote_and_author_points(
    target_type, existing_like, expected, mutation, delta
):
    with project_imports("flask_discussion_backend"):
        from app.dao.engagement_repository import EngagementRepository

        database = TransactionDB(results=[{"user_id": "8"}, existing_like])
        helper = Mock(get_db=Mock(return_value=database))
        with patch("app.dao.engagement_repository.db_helper", helper):
            assert EngagementRepository().toggle_like(target_type, 20, 7) == expected
        assert database.commits == 1
        assert any(mutation in sql for sql, _ in database.test_cursor.executions)
        assert database.test_cursor.executions[-1][1] == (delta, 8)


def test_discussion_engagement_rejects_invalid_missing_self_and_database_failure():
    with project_imports("flask_discussion_backend"):
        from app.dao.engagement_repository import EngagementRepository

        with pytest.raises(ValueError, match="Invalid vote target"):
            EngagementRepository().toggle_like("topic", 1, 7)

        missing = TransactionDB(results=[None])
        helper = Mock(get_db=Mock(return_value=missing))
        with patch("app.dao.engagement_repository.db_helper", helper):
            assert EngagementRepository().toggle_like("thread", 1, 7) == "not_found"
        assert missing.rollbacks == 1 and missing.commits == 0

        own = TransactionDB(results=[{"user_id": 7}])
        helper.get_db.return_value = own
        with patch("app.dao.engagement_repository.db_helper", helper):
            assert EngagementRepository().toggle_like("comment", 1, 7) == "self_vote"
        assert own.rollbacks == 1

        failed = TransactionDB(results=[{"user_id": 8}], fail_at=2)
        helper.get_db.return_value = failed
        with patch("app.dao.engagement_repository.db_helper", helper), pytest.raises(RuntimeError):
            EngagementRepository().toggle_like("thread", 1, 7)
        assert failed.rollbacks == 1


def test_admin_user_repository_successful_graph_deletion_and_empty_dependency_paths():
    with project_imports("flask_admin_backend"):
        from app.dao.user_repository import UserRepository

        helper = Mock()
        empty_graph_db = TransactionDB(results=[[], [], []])
        helper.get_site_db.return_value = empty_graph_db
        with patch("app.dao.user_repository.db_helper", helper):
            assert UserRepository().collect_user_delete_graph(7) == ([], [], [])

        delete_db = TransactionDB()
        helper.get_site_db.return_value = delete_db
        with patch("app.dao.user_repository.db_helper", helper):
            UserRepository().delete_user_graph(7, [10], [20], [21])
        assert delete_db.commits == 1
        assert delete_db.rollbacks == 0
        statements = [sql for sql, _ in delete_db.test_cursor.executions]
        assert statements[-1] == "DELETE FROM users WHERE user_id = %s"
        assert any("DELETE FROM comments WHERE thread_id IN" in sql for sql in statements)


def test_admin_user_role_transaction_rolls_back_on_database_failure():
    with project_imports("flask_admin_backend"):
        from app.dao.user_repository import UserRepository
        from app.models import User

        database = TransactionDB(fail_at=1)
        helper = Mock(get_site_db=Mock(return_value=database))
        with patch("app.dao.user_repository.db_helper", helper), pytest.raises(RuntimeError):
            UserRepository().update_moderator_status(User(9, "User", is_moderator=False))
        assert database.commits == 0
        assert database.rollbacks == 1


def test_admin_module_repository_writes_models_and_rolls_back_all_transaction_types():
    with project_imports("flask_admin_backend"):
        from app.dao.module_repository import ModuleRepository
        from app.models import Module, ModuleAssignment

        helper = Mock()
        helper.get_site_db.return_value = "site-db"
        helper.execute.side_effect = [5, 1]
        module = Module(2, "ICT2", "Testing", "Description")
        with patch("app.dao.module_repository.db_helper", helper):
            repository = ModuleRepository()
            assert repository.insert_module(module) == 5
            assert repository.update_module(module) == 1

        values = [ModuleAssignment(2, 7, "Moderator")]
        for method_name, records in (
            ("replace_programs", ["Security"]),
            ("replace_moderators", values),
            ("replace_access_users", values),
        ):
            database = TransactionDB(fail_at=1)
            helper.get_site_db.return_value = database
            with patch("app.dao.module_repository.db_helper", helper), pytest.raises(RuntimeError):
                getattr(repository, method_name)(2, records)
            assert database.rollbacks == 1
            assert database.commits == 0

        empty_delete = TransactionDB()
        helper.get_site_db.return_value = empty_delete
        with patch("app.dao.module_repository.db_helper", helper):
            repository.delete_module_graph(2, [], [])
        assert empty_delete.commits == 1

        failed_delete = TransactionDB(fail_at=1)
        helper.get_site_db.return_value = failed_delete
        with patch("app.dao.module_repository.db_helper", helper), pytest.raises(RuntimeError):
            repository.delete_module_graph(2, [10], [20])
        assert failed_delete.rollbacks == 1


def test_discussion_report_repository_invalid_operations_fallback_lookup_and_rollbacks():
    with project_imports("flask_discussion_backend"):
        from app.dao.report_repository import ReportRepository

        helper = Mock()
        repository = ReportRepository(Mock())
        with patch("app.dao.report_repository.db_helper", helper):
            with pytest.raises(ValueError, match="Invalid report target"):
                repository.pending_report_exists("topic", 1, 7)
            with pytest.raises(ValueError, match="Invalid report target"):
                repository.insert_report("topic", 1, 7, "Reason")

            helper.fetch_one.side_effect = [
                None,
                {"report_id": 2, "target_type": "comment", "target_id": 20},
            ]
            result = repository.find_target_for_moderator(2, 9)
            assert result.target_type == "comment"
            assert result.target_id == 20

            helper.fetch_one.side_effect = [
                {"report_id": 2, "target_type": "comment", "target_id": 20}
            ]
            assert repository.find_target_for_moderator(2, 9, "comment").target_id == 20

        for method_name in ("hide_reported_comment", "delete_reported_thread"):
            database = TransactionDB(fail_at=1)
            helper.get_db.return_value = database
            with patch("app.dao.report_repository.db_helper", helper), pytest.raises(RuntimeError):
                getattr(repository, method_name)(20, 9)
            assert database.rollbacks == 1
            assert database.commits == 0


def test_discussion_content_transactions_roll_back_and_empty_comment_delete_returns():
    with project_imports("flask_discussion_backend"):
        from app.dao.comment_repository import CommentRepository
        from app.dao.thread_repository import ThreadRepository
        from app.dao.topic_repository import TopicRepository

        helper = Mock()
        for operation in (
            lambda: CommentRepository().select_best_answer(10, 20, 7, 8),
            lambda: CommentRepository().delete_with_reports(20, 7),
            lambda: ThreadRepository().soft_delete_with_reports(10, 7),
            lambda: TopicRepository().delete_graph(3),
        ):
            database = TransactionDB(fail_at=1)
            helper.get_db.return_value = database
            with patch("app.dao.comment_repository.db_helper", helper), patch(
                "app.dao.thread_repository.db_helper", helper
            ), patch("app.dao.topic_repository.db_helper", helper), pytest.raises(RuntimeError):
                operation()
            assert database.rollbacks == 1
            assert database.commits == 0

        empty_delete = TransactionDB(results=[[]])
        helper.get_db.return_value = empty_delete
        repository = CommentRepository()
        with patch("app.dao.comment_repository.db_helper", helper), patch.object(
            repository, "_find_comment_subtree_ids", return_value=[]
        ):
            repository.delete_with_reports(20, 7)
        assert empty_delete.commits == 0
        assert empty_delete.rollbacks == 0


@pytest.mark.parametrize("filter_by,fragment", (("unanswered", "NOT EXISTS"), ("answered", "EXISTS")))
def test_discussion_thread_repository_builds_answer_state_filters(filter_by, fragment):
    with project_imports("flask_discussion_backend"):
        from app.dao.thread_repository import ThreadRepository

        helper = Mock(fetch_all=Mock(return_value=[]))
        with patch("app.dao.thread_repository.db_helper", helper):
            ThreadRepository().find_many(3, filter_by=filter_by, user_id=7)
        assert fragment in helper.fetch_all.call_args.args[0]
