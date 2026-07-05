from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from flask import Flask, session

from support import project_imports


SESSION_CASES = (
    (
        "flask_admin_frontend",
        "admin_id",
        "admin_repository",
        "find_by_id",
        SimpleNamespace(admin_id=7, admin_email="admin@example.com", admin_name="Admin"),
    ),
    (
        "flask_discussion_frontend",
        "user_id",
        "user_repository",
        "find_session_status_by_id",
        {"account_status": "active", "is_moderator": 0, "points_count": 4},
    ),
)


def _put_complete_session(session_module, principal_key, *, last_activity=950, fingerprint=None):
    session[principal_key] = 7
    session[session_module.SESSION_NONCE_KEY] = "nonce"
    session[session_module.SESSION_ISSUED_AT_KEY] = 900
    session[session_module.SESSION_LAST_ACTIVITY_KEY] = last_activity
    session[session_module.SESSION_FINGERPRINT_KEY] = (
        session_module.request_fingerprint() if fingerprint is None else fingerprint
    )


@pytest.mark.parametrize(
    ("project", "principal_key", "repository_name", "lookup_name", "active_record"),
    SESSION_CASES,
)
def test_session_validation_covers_invalid_replayed_fingerprint_expired_and_valid_states(
    project, principal_key, repository_name, lookup_name, active_record
):
    with project_imports(project):
        from app.auth import session as session_module

        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-secret"
        repository = Mock()
        getattr(repository, lookup_name).return_value = active_record

        with patch.object(session_module, repository_name, repository), patch.object(
            session_module.time, "time", return_value=1000
        ):
            with app.test_request_context("/", headers={"User-Agent": "test-agent"}):
                assert session_module.validate_authenticated_session(100) == "anonymous"

            with app.test_request_context("/", headers={"User-Agent": "test-agent"}):
                session[principal_key] = "invalid"
                session[session_module.SESSION_NONCE_KEY] = "nonce"
                assert session_module.validate_authenticated_session(100) == "invalid"
                assert session[principal_key] == "invalid"

            with app.test_request_context("/", headers={"User-Agent": "test-agent"}):
                _put_complete_session(session_module, principal_key)
                session_module.active_session_registry.clear()
                assert session_module.validate_authenticated_session(100) == "invalid"
                assert session[principal_key] == 7

            with app.test_request_context("/", headers={"User-Agent": "test-agent"}):
                _put_complete_session(session_module, principal_key, fingerprint="wrong")
                session_module.active_session_registry.issue(7, "nonce")
                assert session_module.validate_authenticated_session(100) == "invalid"
                assert session[session_module.SESSION_FINGERPRINT_KEY] == "wrong"

            with app.test_request_context("/", headers={"User-Agent": "test-agent"}):
                _put_complete_session(session_module, principal_key, last_activity=899)
                session_module.active_session_registry.issue(7, "nonce")
                assert session_module.validate_authenticated_session(100) == "expired"
                assert session[session_module.SESSION_LAST_ACTIVITY_KEY] == 899

            with app.test_request_context("/", headers={"User-Agent": "test-agent"}):
                _put_complete_session(session_module, principal_key)
                session_module.active_session_registry.issue(7, "nonce")
                getattr(repository, lookup_name).return_value = None
                assert session_module.validate_authenticated_session(100) == "invalid"
                assert session[principal_key] == 7

            with app.test_request_context("/", headers={"User-Agent": "test-agent"}):
                _put_complete_session(session_module, principal_key)
                session_module.active_session_registry.issue(7, "nonce")
                getattr(repository, lookup_name).return_value = active_record
                assert session_module.validate_authenticated_session(100) == "valid"
                assert session[session_module.SESSION_LAST_ACTIVITY_KEY] == 1000
                assert session.permanent is True


def test_admin_current_identity_preserves_stale_state_and_refreshes_profile():
    with project_imports("flask_admin_frontend"):
        from app.auth import session as session_module

        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-secret"
        repository = Mock()
        with app.test_request_context("/"), patch.object(
            session_module, "admin_repository", repository
        ):
            session["admin_email"] = "stale@example.com"
            assert session_module.current_admin() is None
            assert session["admin_email"] == "stale@example.com"

            session["admin_id"] = 7
            repository.find_by_id.return_value = None
            assert session_module.current_admin() is None
            assert session["admin_id"] == 7

            session["admin_id"] = 7
            repository.find_by_id.return_value = SimpleNamespace(
                admin_email="new@example.com", admin_name="New Name"
            )
            assert session_module.current_admin() == {
                "id": 7,
                "email": "new@example.com",
                "name": "New Name",
                "role": "administrator",
            }
            assert session["admin_name"] == "New Name"


def test_discussion_current_identity_preserves_stale_state_and_refreshes_role_and_points():
    with project_imports("flask_discussion_frontend"):
        from app.auth import session as session_module

        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-secret"
        repository = Mock()
        with app.test_request_context("/"), patch.object(
            session_module, "user_repository", repository
        ):
            session["email"] = "stale@example.com"
            assert session_module.current_user() is None
            assert session["email"] == "stale@example.com"

            session["user_id"] = 7
            repository.find_session_status_by_id.return_value = {
                "account_status": "disabled",
                "points_count": 0,
            }
            assert session_module.current_user() is None
            assert session["user_id"] == 7

            session.update(
                user_id=7,
                email="user@example.com",
                display_name="User",
                initial="U",
                is_moderator=False,
            )
            repository.find_session_status_by_id.return_value = {
                "account_status": "active",
                "is_moderator": 1,
                "points_count": 12,
            }
            current = session_module.current_user()
            assert current["role"] == "moderator"
            assert current["is_moderator"] is True
            assert current["points_count"] == 12
            assert session["role"] == "moderator"
