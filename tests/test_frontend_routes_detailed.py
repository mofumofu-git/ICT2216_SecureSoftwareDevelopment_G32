from __future__ import annotations

import importlib
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from werkzeug.exceptions import BadRequest, Forbidden, NotFound
from werkzeug.datastructures import MultiDict

from support import project_imports


def rendered(template_name, **context):
    return template_name, context


@pytest.mark.parametrize(
    ("action", "form", "service_method", "expected_success"),
    [
        (
            "create",
            {
                "user_name": " Alice ",
                "user_email": " Alice@Example.com ",
                "password": "Password123!",
                "enrolled_program": " Security ",
                "cohort": " 2026 ",
            },
            "create_user",
            'User "Alice" created successfully.',
        ),
        ("set_role", {"user_id": "7", "is_moderator": "1"}, "update_user_moderator_status", "User role updated."),
        (
            "update_details",
            {
                "user_id": "7",
                "user_name": " Updated ",
                "user_email": " updated@example.com ",
                "enrolled_program": " CS ",
                "cohort": " 2027 ",
            },
            "update_user_details",
            "User details updated.",
        ),
        ("set_status", {"user_id": "7", "account_status": "disabled"}, "update_user_account_status", "User account status updated."),
        ("delete", {"user_id": "7"}, "delete_user", "User deleted."),
    ],
)
def test_admin_user_routes_handle_each_successful_mutation(action, form, service_method, expected_success):
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.users")
        flask_app = app.create_app()
        service = Mock()
        service.create_user.return_value = 42
        service.get_users.return_value = ["user-row"]
        data = {"action": action, **form}
        with flask_app.test_request_context("/users", method="POST", data=data), patch.object(
            route, "user_service", service
        ), patch.object(route, "render_template", side_effect=rendered), patch.object(route, "log_security_event") as log:
            template, context = route.users.__wrapped__()

        assert template == "users.html"
        assert context["users"] == ["user-row"]
        assert context["error"] == ""
        assert context["success"] == expected_success
        getattr(service, service_method).assert_called_once()
        if action in {"create", "set_role", "set_status", "delete"}:
            log.assert_called_once()


@pytest.mark.parametrize(
    ("action", "method_name", "expected_error"),
    [
        ("create", "create_user", "Invalid user"),
        ("set_role", "update_user_moderator_status", "Invalid role"),
        ("update_details", "update_user_details", "Invalid details"),
        ("set_status", "update_user_account_status", "Invalid status"),
        ("delete", "delete_user", "Invalid user"),
    ],
)
def test_admin_user_routes_surface_domain_errors(action, method_name, expected_error):
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.users")
        flask_app = app.create_app()
        service = Mock()
        getattr(service, method_name).side_effect = ValueError(expected_error)
        service.get_users.return_value = []
        with flask_app.test_request_context(
            "/users", method="POST", data={"action": action, "user_id": "not-a-number"}
        ), patch.object(route, "user_service", service), patch.object(route, "render_template", side_effect=rendered):
            _, context = route.users.__wrapped__()
        assert context["error"] == expected_error
        assert context["success"] == ""
        if action != "create":
            assert getattr(service, method_name).call_args.args[0] == 0


def test_admin_user_route_hides_unexpected_service_errors_from_response():
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.users")
        flask_app = app.create_app()
        service = Mock()
        service.delete_user.side_effect = RuntimeError("database credentials must not leak")
        service.get_users.return_value = []
        with flask_app.test_request_context(
            "/users", method="POST", data={"action": "delete", "user_id": "7"}
        ), patch.object(route, "user_service", service), patch.object(route, "render_template", side_effect=rendered):
            _, context = route.users.__wrapped__()
        assert context["error"] == "Could not delete user. Please try again."
        assert "credentials" not in context["error"]


@pytest.mark.parametrize(
    ("action", "form", "method_name", "success"),
    [
        ("create", [("module_name", " Secure Coding "), ("module_programs", "Security")], "create_module", 'Module "Secure Coding" created.'),
        (
            "edit",
            [("module_id", "2"), ("module_code", " ICT2002 "), ("module_name", " Testing "), ("module_description", " Desc ")],
            "update_module",
            "Module details saved.",
        ),
        ("update_staff", [("module_id", "2"), ("moderator_ids", "7"), ("moderator_ids", "bad")], "update_module_moderators", "Moderator assignments saved."),
        ("update_access", [("module_id", "2"), ("user_ids", "8"), ("user_ids", "bad")], "update_module_access_users", "Module access saved."),
        ("delete", [("module_id", "2")], "delete_module", "Module deleted."),
    ],
)
def test_admin_module_routes_parse_forms_and_handle_all_mutations(action, form, method_name, success):
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.modules")
        flask_app = app.create_app()
        service = Mock()
        service.create_module.return_value = 2
        service.get_module_page_data.return_value = (["module"], ["moderator"], ["program"])
        with flask_app.test_request_context(
            "/modules", method="POST", data=MultiDict([("action", action), *form])
        ), patch.object(
            route, "module_service", service
        ), patch.object(route, "render_template", side_effect=rendered), patch.object(route, "log_security_event"):
            template, context = route.modules.__wrapped__()
        assert template == "modules.html"
        assert context["success"] == success and context["error"] == ""
        getattr(service, method_name).assert_called_once()
        if action == "update_staff":
            assert service.update_module_moderators.call_args.args == (2, [7])
        if action == "update_access":
            assert service.update_module_access_users.call_args.args == (2, [8])


def test_admin_account_route_updates_profile_session_and_logs_password_failures():
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.account")
        flask_app = app.create_app()
        original = SimpleNamespace(admin_id=3, admin_name="Old", admin_email="old@example.com")
        updated = SimpleNamespace(admin_id=3, admin_name="Updated", admin_email="updated@example.com")
        service = Mock()
        service.get_admin_account.return_value = original
        service.update_admin_profile_details.return_value = updated
        with flask_app.test_request_context(
            "/account",
            method="POST",
            data={"action": "profile", "admin_name": " Updated ", "admin_email": " updated@example.com "},
        ), patch.object(route, "current_admin", return_value={"id": 3}), patch.object(
            route, "account_service", service
        ), patch.object(route.dashboard_service, "get_dashboard_stats", return_value="stats"), patch.object(
            route, "render_template", side_effect=rendered
        ):
            _, context = route.account.__wrapped__()
            assert route.session["admin_name"] == "Updated"
            assert route.session["admin_email"] == "updated@example.com"
        assert context["profile_success"] == "Profile updated."

        service.change_admin_password.side_effect = ValueError("Current password is incorrect.")
        with flask_app.test_request_context(
            "/account",
            method="POST",
            data={"action": "password", "current_password": "bad", "new_password": "NewPassword1!", "confirm_password": "NewPassword1!"},
        ), patch.object(route, "current_admin", return_value={"id": 3}), patch.object(
            route, "account_service", service
        ), patch.object(route.dashboard_service, "get_dashboard_stats", return_value="stats"), patch.object(
            route, "render_template", side_effect=rendered
        ), patch.object(route, "log_security_event") as log:
            _, context = route.account.__wrapped__()
        assert context["password_error"] == "Current password is incorrect."
        assert log.call_args.kwargs["outcome"] == "failure"


@pytest.mark.parametrize(
    ("status", "exception"),
    [("not_found", NotFound), ("forbidden", Forbidden)],
)
def test_discussion_topics_page_maps_service_status_to_http_error(status, exception):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.topics")
        flask_app = app.create_app()
        service = Mock()
        service.get_topics_page_data.return_value = (status, None)
        with flask_app.test_request_context("/modules/2/topics"), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "topic_service", service), pytest.raises(exception):
            route.topics.__wrapped__(2)


def test_discussion_topics_and_thread_list_routes_normalize_query_options_and_render_context():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.topics")
        flask_app = app.create_app()
        topics = Mock()
        topics.get_topics_page_data.return_value = (
            "ok",
            {"module": "module", "topics": ["topic"], "can_create_topic": True},
        )
        topics.get_topic_for_user.return_value = ("ok", {"id": 3, "module_id": 2})
        threads = Mock()
        threads.get_threads.return_value = ["thread"]
        with flask_app.test_request_context("/modules/2/topics?q=%20security%20"), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "topic_service", topics), patch.object(route, "render_template", side_effect=rendered):
            template, context = route.topics.__wrapped__(2)
        assert template == "topics.html" and context["search"] == "security"
        topics.get_topics_page_data.assert_called_once_with(2, 7, search="security")

        with flask_app.test_request_context("/topics/3/threads?filter=invalid&sort=invalid&q=test"), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "topic_service", topics), patch.object(route, "thread_service", threads), patch.object(
            route, "render_template", side_effect=rendered
        ):
            template, context = route.topic_threads.__wrapped__(3)
        assert template == "discussions.html"
        assert context["filter_by"] == "all" and context["sort_by"] == "newest"
        threads.get_threads.assert_called_once_with(
            topic_id=3, search="test", filter_by="all", sort_by="newest", user_id=7
        )


@pytest.mark.parametrize(
    ("view_name", "arguments", "service_method", "result", "exception"),
    [
        ("create_topic_route", (2,), "create_topic", "not_found", NotFound),
        ("create_topic_route", (2,), "create_topic", "forbidden", Forbidden),
        ("create_topic_route", (2,), "create_topic", "invalid", BadRequest),
        ("create_thread_route", (3,), "create_thread", "not_found", NotFound),
        ("create_thread_route", (3,), "create_thread", "forbidden", Forbidden),
        ("create_thread_route", (3,), "create_thread", "invalid", BadRequest),
    ],
)
def test_discussion_topic_creation_routes_map_service_results(view_name, arguments, service_method, result, exception):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.topics")
        flask_app = app.create_app()
        service = Mock()
        getattr(service, service_method).return_value = result
        target_name = "topic_service" if service_method == "create_topic" else "thread_service"
        with flask_app.test_request_context(
            "/create", method="POST", data={"topic_name": "Topic", "thread_title": "Title", "thread_body": "Body"}
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, target_name, service
        ), pytest.raises(exception):
            getattr(route, view_name).__wrapped__(*arguments)


def test_discussion_thread_page_renders_replies_and_redirects_new_comment():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_page_data.return_value = (
            "ok",
            {"thread": {"id": 10}, "can_moderate_thread": False, "can_select_best_answer": True},
        )
        comments = Mock()
        comments.get_comments.return_value = (["comment"], 1)
        comments.has_best_answer.return_value = False
        with flask_app.test_request_context("/thread/10"), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "thread_service", threads), patch.object(route, "comment_service", comments), patch.object(
            route, "render_template", side_effect=rendered
        ):
            template, context = route.thread.__wrapped__(10)
        assert template == "thread.html" and context["reply_count"] == 1
        assert context["can_select_best_answer"] is True

        comments.create_comment.return_value = 20
        with flask_app.test_request_context(
            "/thread/10", method="POST", data={"body": " New reply ", "reply_to_id": "0"}
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "thread_service", threads
        ), patch.object(route, "comment_service", comments):
            response = route.thread.__wrapped__(10)
        assert response.status_code == 302 and response.location.endswith("/thread/10#replies")
        comments.create_comment.assert_called_once_with(10, 7, "New reply", 0)


@pytest.mark.parametrize(
    ("view_name", "service_name", "method_name", "method_result", "exception"),
    [
        ("delete_thread_route", "thread_service", "delete_thread", "forbidden", Forbidden),
        ("edit_thread_route", "thread_service", "update_thread", "invalid", BadRequest),
        ("hide_comment_route", "comment_service", "hide_comment", "not_found", NotFound),
        ("delete_comment_route", "comment_service", "delete_comment", "forbidden", Forbidden),
        ("edit_comment_route", "comment_service", "update_comment", "invalid", BadRequest),
        ("select_best_answer", "comment_service", "select_best_answer", "already_selected", BadRequest),
    ],
)
def test_discussion_thread_mutation_routes_map_domain_results(
    view_name, service_name, method_name, method_result, exception
):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_for_user.return_value = ("ok", {"topic_id": 3})
        comments = Mock()
        comments.comment_belongs_to_thread.return_value = True
        target = threads if service_name == "thread_service" else comments
        getattr(target, method_name).return_value = method_result
        arguments = {
            "delete_thread_route": (10,),
            "edit_thread_route": (10,),
            "hide_comment_route": (10, 20),
            "delete_comment_route": (10, 20),
            "edit_comment_route": (10, 20),
            "select_best_answer": (10, 20),
        }[view_name]
        with flask_app.test_request_context(
            "/mutation", method="POST", data={"thread_title": "Title", "thread_body": "Body", "comment_body": "Comment"}
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "thread_service", threads
        ), patch.object(route, "comment_service", comments), pytest.raises(exception):
            getattr(route, view_name).__wrapped__(*arguments)


@pytest.mark.parametrize(
    ("view_name", "target_type", "service_name", "method_name", "result", "exception"),
    [
        ("like", "thread", "engagement_service", "cast_like", "not_found", NotFound),
        ("like", "thread", "engagement_service", "cast_like", "forbidden", Forbidden),
        ("report", "thread", "report_service", "submit_report", "not_found", NotFound),
        ("report", "thread", "report_service", "submit_report", "forbidden", Forbidden),
        ("report", "thread", "report_service", "submit_report", "invalid", BadRequest),
    ],
)
def test_discussion_like_and_report_routes_map_backend_results(
    view_name, target_type, service_name, method_name, result, exception
):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.threads")
        flask_app = app.create_app()
        threads = Mock()
        threads.get_thread_for_user.return_value = ("ok", {"topic_id": 3})
        service = Mock()
        getattr(service, method_name).return_value = result
        data = {"target_type": target_type, "target_id": "10", "reason": "Reason"}
        with flask_app.test_request_context("/action", method="POST", data=data), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "thread_service", threads), patch.object(route, service_name, service), pytest.raises(exception):
            getattr(route, view_name).__wrapped__(10)


@pytest.mark.parametrize(
    ("view_name", "method_name", "result", "exception"),
    [
        ("moderator_hide_comment", "hide_reported_comment", "not_found", NotFound),
        ("moderator_hide_comment", "hide_reported_comment", "invalid_target", BadRequest),
        ("moderator_delete_comment", "delete_reported_comment", "not_found", NotFound),
        ("moderator_delete_thread", "delete_reported_thread", "invalid_target", BadRequest),
        ("moderator_dismiss_report", "dismiss_report", "not_found", NotFound),
    ],
)
def test_moderator_routes_enforce_role_and_map_service_errors(view_name, method_name, result, exception):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.reports")
        flask_app = app.create_app()
        service = Mock()
        getattr(service, method_name).return_value = result
        with flask_app.test_request_context("/moderator", method="POST"), patch.object(
            route, "current_user", return_value={"id": 7, "is_moderator": True}
        ), patch.object(route, "report_service", service), pytest.raises(exception):
            getattr(route, view_name).__wrapped__(1)

        with flask_app.test_request_context("/moderator", method="POST"), patch.object(
            route, "current_user", return_value={"id": 8, "is_moderator": False}
        ), pytest.raises(Forbidden):
            getattr(route, view_name).__wrapped__(1)


def test_discussion_account_profile_validation_success_and_contributions_context():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.account")
        flask_app = app.create_app()
        account = SimpleNamespace(user_email="old@example.com", user_name="Old")
        updated = SimpleNamespace(user_email="new@example.com", user_name="New")
        service = Mock()
        service.get_user_account.side_effect = [account, updated]
        with flask_app.test_request_context(
            "/account",
            method="POST",
            data={"action": "profile", "user_name": " New ", "user_email": " new@example.com ", "enrolled_program": "", "cohort": ""},
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "account_service", service
        ), patch.object(route.auth_service, "get_user_by_email", return_value=None), patch.object(
            route, "render_template", side_effect=rendered
        ):
            _, context = route.account.__wrapped__()
            assert route.session["email"] == "new@example.com"
            assert route.session["display_name"] == "New"
        service.update_user_profile.assert_called_once_with(
            7, "New", "new@example.com", "PROGRAM_PLACEHOLDER", "COHORT_PLACEHOLDER"
        )
        assert context["profile_success"] == "Profile updated."

        service.get_user_account.side_effect = None
        service.get_user_account.return_value = updated
        service.get_user_contribution_summary.return_value = {"calculated_points": 10}
        history = Mock()
        history.get_user_history.return_value = (["thread"], ["comment"])
        with flask_app.test_request_context("/contributions"), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "account_service", service), patch.object(route, "history_service", history), patch.object(
            route, "render_template", side_effect=rendered
        ):
            template, context = route.contributions.__wrapped__()
        assert template == "contributions.html"
        assert context["threads"] == ["thread"] and context["comments"] == ["comment"]


def test_discussion_password_reset_routes_rate_limit_record_and_clear_attempts():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.auth.routes")
        flask_app = app.create_app()
        limiter = Mock()
        limiter.is_limited.return_value = False
        with flask_app.test_request_context(
            "/reset-password/token", method="POST", data={"password": "NewPassword1!", "confirm_password": "NewPassword1!"}
        ), patch.object(route, "current_user", return_value=None), patch.object(route, "rate_limiter", limiter), patch.object(
            route.auth_service, "reset_password"
        ) as reset, patch.object(route, "render_template", side_effect=rendered), patch.object(route, "log_security_event"):
            template, context = route.reset_password("token")
        assert template == "reset_password.html"
        assert context["success"] == "Password reset. You can now log in."
        reset.assert_called_once_with("token", "NewPassword1!", "NewPassword1!")
        limiter.clear.assert_called_once()

        limiter.reset_mock()
        limiter.is_limited.return_value = True
        with flask_app.test_request_context("/forgot-password", method="POST", data={"email": "user@example.com"}), patch.object(
            route, "current_user", return_value=None
        ), patch.object(route, "rate_limiter", limiter), patch.object(route, "render_template", side_effect=rendered), patch.object(
            route, "log_security_event"
        ):
            response, status = route.forgot_password()
        assert status == 429
        assert response[1]["error"].startswith("Too many password reset requests")


def test_discussion_password_reset_link_is_validated_before_form_is_rendered():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.auth.routes")
        flask_app = app.create_app()
        with flask_app.test_request_context("/reset-password/token"), patch.object(
            route, "current_user", return_value=None
        ), patch.object(
            route.auth_service,
            "get_password_reset_status",
            return_value={"seconds_remaining": 3550},
        ), patch.object(route, "render_template", side_effect=rendered):
            template, context = route.reset_password("token")

        assert template == "reset_password.html"
        assert context["link_valid"] is True
        assert context["seconds_remaining"] == 3550

        with flask_app.test_request_context("/reset-password/expired"), patch.object(
            route, "current_user", return_value=None
        ), patch.object(
            route.auth_service,
            "get_password_reset_status",
            side_effect=ValueError("This reset link is invalid or expired."),
        ), patch.object(route, "render_template", side_effect=rendered):
            _, context = route.reset_password("expired")

        assert context["link_valid"] is False
        assert context["error"] == "This reset link is invalid or expired."
