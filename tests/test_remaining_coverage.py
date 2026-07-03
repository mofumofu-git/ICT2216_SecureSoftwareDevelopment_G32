from __future__ import annotations

import importlib
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from flask import Blueprint, Flask, abort
from werkzeug.exceptions import Forbidden

from support import project_imports


FRONTENDS = ("flask_admin_frontend", "flask_discussion_frontend")


@pytest.mark.parametrize("project", FRONTENDS)
def test_backend_client_handles_non_json_http_errors_and_non_ok_responses(project):
    with project_imports(project):
        from app import backend_client

        app = Flask(__name__)
        app.config.update(BACKEND_URL="http://backend", INTERNAL_TOKEN="token")
        response = Mock()
        with app.app_context(), patch.object(
            backend_client.requests, "post", return_value=response
        ):
            response.json.side_effect = ValueError("not json")
            response.raise_for_status.side_effect = backend_client.requests.RequestException(
                "bad status"
            )
            with pytest.raises(backend_client.BackendError, match="Backend request failed"):
                backend_client.rpc_call("service", "method", (), {})

            response.raise_for_status.side_effect = None
            with pytest.raises(backend_client.BackendError, match="invalid response"):
                backend_client.rpc_call("service", "method", (), {})

            response.json.side_effect = None
            response.json.return_value = {"error": {"message": "Backend rejected request"}}
            response.ok = False
            with pytest.raises(backend_client.BackendError, match="Backend rejected request"):
                backend_client.rpc_call("service", "method", (), {})


@pytest.mark.parametrize("project", FRONTENDS)
def test_frontend_security_handlers_cover_static_forbidden_and_server_error(project):
    with project_imports(project):
        import app

        controls = importlib.import_module("app.security_controls")
        flask_app = app.create_app()

        @flask_app.get("/coverage-forbidden")
        def coverage_forbidden():
            abort(403)

        @flask_app.get("/coverage-error")
        def coverage_error():
            raise RuntimeError("expected test error")

        flask_app.config.update(TESTING=False, PROPAGATE_EXCEPTIONS=False)
        with patch.object(controls, "render_template", return_value="error-page"), patch.object(
            controls, "log_security_event"
        ) as log:
            client = flask_app.test_client()
            assert client.get("/static/missing.css").status_code == 404
            assert client.get("/coverage-forbidden").status_code == 403
            assert client.get("/coverage-error").status_code == 500
        assert any(call.args[0] == "application_error" for call in log.call_args_list)


def test_frontend_auth_decorators_redirect_forbid_and_allow_expected_roles():
    for project in FRONTENDS:
        with project_imports(project):
            from app.auth import session as session_module

            app = Flask(__name__)
            auth = Blueprint("auth", __name__)

            @auth.get("/login")
            def login():
                return "login"

            app.register_blueprint(auth)
            with app.test_request_context("/protected"):
                if project == "flask_admin_frontend":
                    with patch.object(session_module, "current_admin", return_value=None):
                        assert session_module.login_required(lambda: "ok")().status_code == 302
                    with patch.object(
                        session_module,
                        "current_admin",
                        return_value={"role": "student"},
                    ), pytest.raises(Forbidden):
                        session_module.administrator_required(lambda: "ok")()
                    with patch.object(
                        session_module,
                        "current_admin",
                        return_value={"role": "administrator"},
                    ):
                        assert session_module.administrator_required(lambda: "ok")() == "ok"
                else:
                    with patch.object(session_module, "current_user", return_value=None):
                        assert session_module.login_required(lambda: "ok")().status_code == 302
                    with patch.object(
                        session_module, "current_user", return_value={"id": 7}
                    ):
                        assert session_module.login_required(lambda: "ok")() == "ok"


def test_discussion_auth_routes_cover_redirects_forgot_password_and_reset_failure():
    with project_imports("flask_discussion_frontend"):
        import app

        route = importlib.import_module("app.auth.routes")
        flask_app = app.create_app()
        render = lambda name, **context: (name, context)

        for view, args in ((route.login, ()), (route.forgot_password, ()), (route.reset_password, ("token",))):
            with flask_app.test_request_context("/auth"), patch.object(
                route, "current_user", return_value={"id": 7}
            ):
                assert view(*args).location.endswith("/modules")

        limiter = Mock()
        limiter.is_limited.return_value = False
        with flask_app.test_request_context(
            "/forgot-password", method="POST", data={"email": ""}
        ), patch.object(route, "current_user", return_value=None), patch.object(
            route, "rate_limiter", limiter
        ), patch.object(route, "render_template", side_effect=render):
            _, context = route.forgot_password()
        assert context["error"] == "Please enter your email."

        with flask_app.test_request_context(
            "/forgot-password", method="POST", data={"email": "user@example.com"}
        ), patch.object(route, "current_user", return_value=None), patch.object(
            route, "rate_limiter", limiter
        ), patch.object(route.auth_service, "create_password_reset") as create, patch.object(
            route, "render_template", side_effect=render
        ):
            _, context = route.forgot_password()
        assert context["success"].startswith("If that email is registered")
        create.assert_called_once()

        limiter.is_limited.return_value = True
        with flask_app.test_request_context("/reset-password/token", method="POST"), patch.object(
            route, "current_user", return_value=None
        ), patch.object(route, "rate_limiter", limiter), patch.object(
            route, "render_template", side_effect=render
        ), patch.object(route, "log_security_event"):
            response, status = route.reset_password("token")
        assert status == 429
        assert response[1]["error"].startswith("Too many reset attempts")

        limiter.is_limited.return_value = False
        with flask_app.test_request_context(
            "/reset-password/token",
            method="POST",
            data={"password": "NewPassword1!", "confirm_password": "NewPassword1!"},
        ), patch.object(route, "current_user", return_value=None), patch.object(
            route, "rate_limiter", limiter
        ), patch.object(
            route.auth_service, "reset_password", side_effect=ValueError("Reset rejected")
        ), patch.object(
            route.auth_service,
            "get_password_reset_status",
            side_effect=ValueError("Invalid token"),
        ), patch.object(route, "render_template", side_effect=render), patch.object(
            route, "log_security_event"
        ) as log:
            _, context = route.reset_password("token")
        assert context["error"] == "Invalid token"
        limiter.record.assert_called()
        assert any(call.args[0] == "password_reset_failure" for call in log.call_args_list)


def test_discussion_auth_service_creation_invalid_status_and_smtp_failures(monkeypatch):
    with project_imports("flask_discussion_backend"):
        from app.auth import services

        repository = Mock()
        repository.insert_user.return_value = 7
        service = services.AuthService(repository)
        assert service.create_user(
            "user@example.com", "Password1!", "User", "Security", "2026"
        ) == 7
        created = repository.insert_user.call_args.args[0]
        assert created.user_email == "user@example.com"
        assert created.user_password != "Password1!"

        with pytest.raises(ValueError, match="Invalid reset link"):
            service.get_password_reset_status("")

        repository.find_valid_password_reset_token.return_value = {
            "user_id": 7,
            "token_id": 2,
        }
        repository.find_account_by_id.return_value = None
        with pytest.raises(ValueError, match="invalid or expired"):
            service.reset_password("token", "NewPassword1!", "NewPassword1!")

        monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
        monkeypatch.setenv("SMTP_FROM", "sender@example.invalid")
        monkeypatch.setenv("SMTP_TLS", "true")
        monkeypatch.setenv("SMTP_PORT", "invalid")
        with pytest.raises(ValueError, match="SMTP_PORT must be a number"):
            service._send_reset_email("user@example.com", "https://example.com/reset")

        monkeypatch.setenv("SMTP_PORT", "587")
        with patch.object(services.smtplib, "SMTP", side_effect=OSError("offline")), pytest.raises(
            ValueError, match="Unable to send reset email"
        ):
            service._send_reset_email("user@example.com", "https://example.com/reset")


def test_admin_services_cover_missing_account_and_user_validation_branches():
    with project_imports("flask_admin_backend"):
        from app.services.account import AccountService
        from app.services.users import UserService

        admin_repository = Mock()
        account = AccountService(admin_repository)
        with pytest.raises(ValueError, match="Name and email are required"):
            account.update_admin_profile_details(1, "", "")
        admin_repository.name_exists_for_other_admin.return_value = False
        admin_repository.email_exists_for_other_admin.return_value = False
        admin_repository.find_by_id.return_value = None
        with pytest.raises(ValueError, match="Admin account not found"):
            account.update_admin_profile_details(1, "Admin", "admin@example.com")
        with pytest.raises(ValueError, match="complete all password fields"):
            account.change_admin_password(1, "", "", "")
        with pytest.raises(ValueError, match="Admin account not found"):
            account.change_admin_password(1, "OldPassword1!", "NewPassword1!", "NewPassword1!")

        user_repository = Mock()
        users = UserService(user_repository)
        with pytest.raises(ValueError, match="Invalid user"):
            users.update_user_details(0, "User", "u@example.com", "Security", "2026")
        with pytest.raises(ValueError, match="All user details are required"):
            users.update_user_details(1, "", "u@example.com", "Security", "2026")
        user_repository.find_by_id.return_value = None
        with pytest.raises(ValueError, match="User not found"):
            users.update_user_details(1, "User", "u@example.com", "Security", "2026")
        with pytest.raises(ValueError, match="User not found"):
            users.update_user_account_status(1, "active")
        with pytest.raises(ValueError, match="User not found"):
            users.delete_user(1)


def test_discussion_services_cover_missing_content_and_access_branches():
    with project_imports("flask_discussion_backend"):
        from app.services.comments import CommentService
        from app.services.engagement import EngagementService
        from app.services.threads import ThreadService

        threads_repository = Mock()
        topics_repository = Mock()
        users_repository = Mock()
        thread_service = ThreadService(threads_repository, users_repository, topics_repository)
        assert thread_service.get_threads() == []
        topics_repository.find_by_id.return_value = None
        assert thread_service.get_threads(3, user_id=7) == []
        thread_service.get_thread_for_user = Mock(return_value=("forbidden", None))
        assert thread_service.get_thread_page_data(10, 7) == ("forbidden", None)
        thread_service.get_thread = Mock(return_value=None)
        assert thread_service.update_thread(10, 7, "Title", "Body") == "not_found"
        assert thread_service.delete_thread(10, 7) == "not_found"
        thread_service.get_thread.return_value = {"author_id": 7, "module_id": 2}
        assert thread_service.update_thread(10, 7, "", "") == "invalid"

        comments_repository = Mock()
        comment_service = CommentService(comments_repository, threads_repository, users_repository)
        threads_repository.find_by_id.return_value = None
        assert comment_service.get_comments(10, viewer_id=7) == ([], 0)
        comments_repository.find_context.return_value = None
        assert comment_service.hide_comment(20, 7) == "not_found"
        assert comment_service.update_comment(20, 7, "Body") == "not_found"
        assert comment_service.delete_comment(20, 7) == "not_found"
        assert comment_service.select_best_answer(10, 20, 7) == "not_found"

        target_repository = Mock()
        engagement = EngagementService(Mock(), target_repository)
        target_repository.find_target_context.return_value = None
        assert engagement.cast_like("thread", 10, 7) == "not_found"
        target_repository.find_target_context.return_value = {"module_id": 2}
        with patch("app.services.engagement.access_control.can_access_module", return_value=False):
            assert engagement.cast_like("thread", 10, 7) == "forbidden"
