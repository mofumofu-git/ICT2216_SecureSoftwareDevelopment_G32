from __future__ import annotations

import importlib
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from werkzeug.exceptions import BadRequest, Forbidden, NotFound

from support import project_imports


def rendered(template_name, **context):
    return template_name, context


ADMIN_MODULE_ACTIONS = (
    ("create", "create_module", "Could not create module. Please try again."),
    ("edit", "update_module", "Could not update module. Please try again."),
    (
        "update_staff",
        "update_module_moderators",
        "Could not update moderators. Please try again.",
    ),
    (
        "update_access",
        "update_module_access_users",
        "Could not update module access. Please try again.",
    ),
    ("delete", "delete_module", "Could not delete module. Please try again."),
)


@pytest.mark.parametrize("action,method_name,_", ADMIN_MODULE_ACTIONS)
def test_admin_module_route_surfaces_all_domain_errors(action, method_name, _):
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.modules")
        flask_app = app.create_app()
        service = Mock()
        getattr(service, method_name).side_effect = ValueError("Domain validation failed")
        service.get_module_page_data.return_value = ([], [], [])
        with flask_app.test_request_context(
            "/modules",
            method="POST",
            data={"action": action, "module_id": "invalid"},
        ), patch.object(route, "module_service", service), patch.object(
            route, "render_template", side_effect=rendered
        ):
            _, context = route.modules.__wrapped__()

        assert context["error"] == "Domain validation failed"
        assert context["success"] == ""


@pytest.mark.parametrize("action,method_name,safe_message", ADMIN_MODULE_ACTIONS)
def test_admin_module_route_masks_all_unexpected_errors(action, method_name, safe_message):
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.modules")
        flask_app = app.create_app()
        service = Mock()
        getattr(service, method_name).side_effect = RuntimeError("database secret")
        service.get_module_page_data.return_value = ([], [], [])
        with flask_app.test_request_context(
            "/modules",
            method="POST",
            data={"action": action, "module_id": "invalid"},
        ), patch.object(route, "module_service", service), patch.object(
            route, "render_template", side_effect=rendered
        ):
            _, context = route.modules.__wrapped__()

        assert context["error"] == safe_message
        assert "secret" not in context["error"]


def test_admin_account_covers_profile_failure_and_password_success():
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.account")
        flask_app = app.create_app()
        account = SimpleNamespace(admin_id=3, admin_name="Admin", admin_email="a@example.com")
        service = Mock()
        service.get_admin_account.return_value = account
        service.update_admin_profile_details.side_effect = ValueError("Duplicate profile")

        with flask_app.test_request_context(
            "/account",
            method="POST",
            data={"action": "profile", "admin_name": "Admin", "admin_email": "a@example.com"},
        ), patch.object(route, "current_admin", return_value={"id": 3}), patch.object(
            route, "account_service", service
        ), patch.object(route.dashboard_service, "get_dashboard_stats", return_value={}), patch.object(
            route, "render_template", side_effect=rendered
        ):
            _, context = route.account.__wrapped__()
        assert context["profile_error"] == "Duplicate profile"

        service.change_admin_password.return_value = account
        with flask_app.test_request_context(
            "/account",
            method="POST",
            data={
                "action": "password",
                "current_password": "OldPassword1!",
                "new_password": "NewPassword1!",
                "confirm_password": "NewPassword1!",
            },
        ), patch.object(route, "current_admin", return_value={"id": 3}), patch.object(
            route, "account_service", service
        ), patch.object(route.dashboard_service, "get_dashboard_stats", return_value={}), patch.object(
            route, "render_template", side_effect=rendered
        ), patch.object(route, "log_security_event") as log:
            _, context = route.account.__wrapped__()
        assert context["password_success"] == "Password changed."
        assert log.call_args.kwargs["outcome"] == "success"


def test_admin_dashboard_index_and_page_render():
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.dashboard")
        flask_app = app.create_app()
        with flask_app.test_request_context("/"):
            response = route.index()
        assert response.status_code == 302
        assert response.location.endswith("/dashboard")

        with flask_app.test_request_context("/dashboard"), patch.object(
            route, "current_admin", return_value={"id": 1}
        ), patch.object(route.dashboard_service, "get_dashboard_stats", return_value={"users": 2}), patch.object(
            route, "render_template", side_effect=rendered
        ):
            template, context = route.dashboard.__wrapped__()
        assert template == "dashboard.html"
        assert context["stats"] == {"users": 2}


@pytest.mark.parametrize(
    "action,method_name,safe_message",
    (
        ("create", "create_user", "Could not create user. Please try again."),
        ("set_role", "update_user_moderator_status", "Could not update user role. Please try again."),
        ("update_details", "update_user_details", "Could not update user details. Please try again."),
        ("set_status", "update_user_account_status", "Could not update account status. Please try again."),
    ),
)
def test_admin_user_route_masks_remaining_unexpected_errors(action, method_name, safe_message):
    with project_imports("flask_admin_frontend"):
        import app

        route = importlib.import_module("app.routes.users")
        flask_app = app.create_app()
        service = Mock()
        getattr(service, method_name).side_effect = RuntimeError("database secret")
        service.get_users.return_value = []
        with flask_app.test_request_context(
            "/users", method="POST", data={"action": action, "user_id": "7"}
        ), patch.object(route, "user_service", service), patch.object(
            route, "render_template", side_effect=rendered
        ), patch.object(route, "set_activity_result") as activity:
            _, context = route.users.__wrapped__()
        assert context["error"] == safe_message
        assert "secret" not in context["error"]
        if action == "update_details":
            activity.assert_called_once_with("failure")


def test_discussion_index_modules_and_history_routes_cover_success_and_invalid_search():
    with project_imports("flask_discussion_frontend"):
        import app

        modules_route = importlib.import_module("app.routes.modules")
        history_route = importlib.import_module("app.routes.history")
        flask_app = app.create_app()

        with flask_app.test_request_context("/"), patch.object(
            modules_route, "current_user", return_value=None
        ):
            assert modules_route.index().location.endswith("/login")
        with flask_app.test_request_context("/"), patch.object(
            modules_route, "current_user", return_value={"id": 7}
        ):
            assert modules_route.index().location.endswith("/modules")

        service = Mock()
        service.get_modules.return_value = ["module"]
        with flask_app.test_request_context("/modules?q=security"), patch.object(
            modules_route, "current_user", return_value={"id": 7}
        ), patch.object(modules_route, "module_service", service), patch.object(
            modules_route, "render_template", side_effect=rendered
        ):
            template, context = modules_route.modules.__wrapped__()
        assert template == "modules.html"
        assert context["modules"] == ["module"]
        service.get_modules.assert_called_once_with(search="security", user_id=7)

        with flask_app.test_request_context("/modules?q=" + "x" * 101), patch.object(
            modules_route, "current_user", return_value={"id": 7}
        ), pytest.raises(BadRequest):
            modules_route.modules.__wrapped__()

        history_service = Mock()
        history_service.get_user_history.return_value = (["thread"], ["comment"])
        with flask_app.test_request_context("/history"), patch.object(
            history_route, "current_user", return_value={"id": 7}
        ), patch.object(history_route, "history_service", history_service), patch.object(
            history_route, "render_template", side_effect=rendered
        ):
            template, context = history_route.history.__wrapped__()
        assert template == "history.html"
        assert context["comments"] == ["comment"]


@pytest.mark.parametrize(
    "form,existing_user,expected_error",
    (
        ({"user_name": "", "user_email": ""}, None, "Name and email are required."),
        ({"user_name": "x" * 65, "user_email": "a@example.com"}, None, "Name must be 64 characters or fewer."),
        ({"user_name": "User", "user_email": "x" * 121}, None, "Email must be 120 characters or fewer."),
        (
            {"user_name": "User", "user_email": "a@example.com", "enrolled_program": "x" * 65},
            None,
            "Program must be 64 characters or fewer.",
        ),
        (
            {"user_name": "User", "user_email": "a@example.com", "cohort": "x" * 33},
            None,
            "Cohort must be 32 characters or fewer.",
        ),
        (
            {"user_name": "User", "user_email": "used@example.com"},
            {"user_id": 8},
            "Another account already uses that email.",
        ),
    ),
)
def test_discussion_account_covers_each_profile_validation_branch(
    form, existing_user, expected_error
):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.account")
        flask_app = app.create_app()
        service = Mock()
        service.get_user_account.return_value = SimpleNamespace(
            user_email="old@example.com", user_name="Old"
        )
        with flask_app.test_request_context(
            "/account", method="POST", data={"action": "profile", **form}
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "account_service", service
        ), patch.object(route.auth_service, "get_user_by_email", return_value=existing_user), patch.object(
            route, "render_template", side_effect=rendered
        ):
            _, context = route.account.__wrapped__()

        assert context["profile_error"] == expected_error
        service.update_user_profile.assert_not_called()


@pytest.mark.parametrize("password_error", (None, "Current password is incorrect."))
def test_discussion_account_password_success_and_failure_are_logged(password_error):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.account")
        flask_app = app.create_app()
        service = Mock()
        account = SimpleNamespace(user_email="user@example.com", user_name="User")
        service.get_user_account.return_value = account
        if password_error:
            service.change_user_password.side_effect = ValueError(password_error)
        else:
            service.change_user_password.return_value = account
        with flask_app.test_request_context(
            "/account",
            method="POST",
            data={
                "action": "password",
                "current_password": "OldPassword1!",
                "new_password": "NewPassword1!",
                "confirm_password": "NewPassword1!",
            },
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "account_service", service
        ), patch.object(route, "render_template", side_effect=rendered), patch.object(
            route, "log_security_event"
        ) as log:
            _, context = route.account.__wrapped__()

        expected_outcome = "failure" if password_error else "success"
        assert log.call_args.kwargs["outcome"] == expected_outcome
        if password_error:
            assert context["password_error"] == password_error
        else:
            assert context["password_success"] == "Password changed."


def test_discussion_account_surfaces_profile_service_validation_error():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.account")
        flask_app = app.create_app()
        service = Mock()
        service.get_user_account.return_value = SimpleNamespace(
            user_email="user@example.com", user_name="User"
        )
        service.update_user_profile.side_effect = ValueError("Profile rejected")
        with flask_app.test_request_context(
            "/account",
            method="POST",
            data={"action": "profile", "user_name": "User", "user_email": "user@example.com"},
        ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
            route, "account_service", service
        ), patch.object(route.auth_service, "get_user_by_email", return_value=None), patch.object(
            route, "render_template", side_effect=rendered
        ):
            _, context = route.account.__wrapped__()
        assert context["profile_error"] == "Profile rejected"


MODERATOR_MUTATIONS = (
    ("moderator_hide_comment", "hide_reported_comment", "comment"),
    ("moderator_delete_comment", "delete_reported_comment", "comment"),
    ("moderator_delete_thread", "delete_reported_thread", "thread"),
    ("moderator_dismiss_report", "dismiss_report", None),
)


@pytest.mark.parametrize("view_name,method_name,target_type", MODERATOR_MUTATIONS)
def test_moderator_mutation_successes_record_identifiers_and_redirect(
    view_name, method_name, target_type
):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.reports")
        flask_app = app.create_app()
        service = Mock()
        target = {"target_type": target_type, "target_id": 20, "thread_id": 10, "module_id": 2}
        service.get_report_target_for_moderator.return_value = target
        getattr(service, method_name).return_value = "success"

        with flask_app.test_request_context("/moderator", method="POST"), patch.object(
            route, "current_user", return_value={"id": 7, "is_moderator": True}
        ), patch.object(route, "report_service", service), patch.object(
            route, "set_activity_identifiers"
        ) as identifiers, patch.object(route, "log_security_event") as log:
            response = getattr(route, view_name).__wrapped__(1)

        assert response.status_code == 302
        assert response.location.endswith("/moderator/reports")
        assert identifiers.call_args.kwargs["report_id"] == 1
        assert identifiers.call_args.kwargs["module_id"] == 2
        log.assert_called_once()


def test_moderator_report_listing_forbidden_and_success():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.reports")
        flask_app = app.create_app()
        with flask_app.test_request_context("/moderator/reports"), patch.object(
            route, "current_user", return_value={"id": 7, "is_moderator": False}
        ), pytest.raises(Forbidden):
            route.moderator_reports.__wrapped__()

        service = Mock()
        service.get_report_groups_for_moderator.return_value = ["group"]
        with flask_app.test_request_context("/moderator/reports"), patch.object(
            route, "current_user", return_value={"id": 7, "is_moderator": True}
        ), patch.object(route, "report_service", service), patch.object(
            route, "render_template", side_effect=rendered
        ):
            template, context = route.moderator_reports.__wrapped__()
        assert template == "moderator_reports.html"
        assert context["report_groups"] == ["group"]


@pytest.mark.parametrize(
    "view_name,method_name,result,exception",
    (
        ("moderator_delete_comment", "delete_reported_comment", "invalid_target", BadRequest),
        ("moderator_delete_thread", "delete_reported_thread", "not_found", NotFound),
    ),
)
def test_remaining_moderator_result_branches(view_name, method_name, result, exception):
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


def test_topic_mutation_successes_and_invalid_search_redirect_correctly():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.topics")
        flask_app = app.create_app()
        topics = Mock()
        topics.get_topic_for_user.return_value = ("ok", {"module_id": 2})
        topics.create_topic.return_value = 4
        topics.delete_topic.return_value = "success"
        topics.update_topic.return_value = "success"
        threads = Mock()
        threads.create_thread.return_value = 9

        cases = (
            ("create_topic_route", (2,), {"topic_name": " Topic "}, "/modules/2/topics"),
            ("delete_topic_route", (4,), {}, "/modules/2/topics"),
            ("edit_topic_route", (4,), {"topic_name": " Updated "}, "/modules/2/topics"),
            (
                "create_thread_route",
                (4,),
                {"thread_title": " Title ", "thread_body": " Body "},
                "/thread/9",
            ),
        )
        for view_name, args, data, location in cases:
            with flask_app.test_request_context("/mutation", method="POST", data=data), patch.object(
                route, "current_user", return_value={"id": 7}
            ), patch.object(route, "topic_service", topics), patch.object(
                route, "thread_service", threads
            ):
                response = getattr(route, view_name).__wrapped__(*args)
            assert response.status_code == 302
            assert response.location.endswith(location)

        with flask_app.test_request_context("/topics/4/threads?q=" + "x" * 101), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "topic_service", topics), pytest.raises(BadRequest):
            route.topic_threads.__wrapped__(4)


@pytest.mark.parametrize("view_name,status,exception", (
    ("delete_topic_route", "not_found", NotFound),
    ("delete_topic_route", "forbidden", Forbidden),
    ("edit_topic_route", "not_found", NotFound),
    ("edit_topic_route", "forbidden", Forbidden),
    ("topic_threads", "not_found", NotFound),
    ("topic_threads", "forbidden", Forbidden),
))
def test_topic_lookup_statuses_map_to_http_errors(view_name, status, exception):
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.topics")
        flask_app = app.create_app()
        service = Mock()
        service.get_topic_for_user.return_value = (status, None)
        method = "POST" if view_name != "topic_threads" else "GET"
        with flask_app.test_request_context("/topic", method=method), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "topic_service", service), pytest.raises(exception):
            getattr(route, view_name).__wrapped__(4)


def test_remaining_topic_validation_and_result_branches():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.routes.topics")
        flask_app = app.create_app()
        service = Mock()
        service.get_topics_page_data.return_value = ("ok", {})
        with flask_app.test_request_context("/topics?q=" + "x" * 101), patch.object(
            route, "current_user", return_value={"id": 7}
        ), patch.object(route, "topic_service", service), pytest.raises(BadRequest):
            route.topics.__wrapped__(2)

        service.get_topic_for_user.return_value = ("ok", {"module_id": 2})
        cases = (
            ("delete_topic_route", "delete_topic", "forbidden", Forbidden),
            ("edit_topic_route", "update_topic", "forbidden", Forbidden),
            ("edit_topic_route", "update_topic", "invalid", BadRequest),
        )
        for view_name, method_name, result, exception in cases:
            getattr(service, method_name).return_value = result
            with flask_app.test_request_context(
                "/topic", method="POST", data={"topic_name": "Topic"}
            ), patch.object(route, "current_user", return_value={"id": 7}), patch.object(
                route, "topic_service", service
            ), pytest.raises(exception):
                getattr(route, view_name).__wrapped__(4)
