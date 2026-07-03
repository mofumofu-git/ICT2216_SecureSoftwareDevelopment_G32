from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from flask import Flask

from support import ROOT, project_imports


FRONTEND_PROJECTS = ("flask_admin_frontend", "flask_discussion_frontend")
BACKEND_PROJECTS = ("flask_admin_backend", "flask_discussion_backend")


@pytest.mark.parametrize(
    ("project", "templates"),
    [
        ("flask_admin_frontend", ("users.html", "account.html")),
        ("flask_discussion_frontend", ("account.html", "reset_password.html")),
    ],
)
def test_password_forms_expose_live_complexity_requirements(project, templates):
    for template in templates:
        source = (ROOT / project / "app" / "templates" / template).read_text(encoding="utf-8")
        assert "data-password-input" in source
        assert 'aria-describedby="password-requirements"' in source
        for rule in ("length", "lowercase", "uppercase", "number", "special"):
            assert f'data-password-rule="{rule}"' in source

    script = (ROOT / project / "app" / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert "initializePasswordRequirements" in script
    assert 'item.classList.toggle("is-met", isMet)' in script


@pytest.mark.parametrize("project", FRONTEND_PROJECTS)
def test_attr_dict_supports_nested_attribute_and_mapping_access(project):
    with project_imports(project):
        from app.backend_client import AttrDict, _wrap

        result = _wrap({"user": {"name": "Alice"}, "items": [{"id": 1}]})
        assert isinstance(result, AttrDict)
        assert result.user.name == "Alice"
        assert result["items"][0].id == 1
        result.user.name = "Updated"
        assert result["user"]["name"] == "Updated"
        with pytest.raises(AttributeError, match="missing"):
            _ = result.missing


@pytest.mark.parametrize("project", FRONTEND_PROJECTS)
def test_rpc_call_sends_expected_request_and_wraps_success_payload(project):
    with project_imports(project):
        from app.backend_client import rpc_call

        app = Flask(__name__)
        app.config.update(BACKEND_URL="http://backend.internal/", INTERNAL_TOKEN="internal-secret")
        response = Mock()
        response.ok = True
        response.json.return_value = {"ok": True, "result": {"rows": [{"id": 4}]}}
        with app.app_context(), patch("app.backend_client.requests.post", return_value=response) as post:
            result = rpc_call("module_service", "get_modules", ("search",), {"user_id": 7})
        post.assert_called_once_with(
            "http://backend.internal/rpc",
            json={
                "target": "module_service",
                "method": "get_modules",
                "args": ["search"],
                "kwargs": {"user_id": 7},
            },
            headers={"X-Internal-Token": "internal-secret"},
            timeout=30,
        )
        response.raise_for_status.assert_not_called()
        assert result.rows[0].id == 4


@pytest.mark.parametrize("project", FRONTEND_PROJECTS)
def test_rpc_call_maps_domain_and_backend_errors(project):
    with project_imports(project):
        from app.backend_client import BackendError, rpc_call

        app = Flask(__name__)
        app.config.update(BACKEND_URL="http://backend", INTERNAL_TOKEN="token")
        response = Mock()
        with app.app_context(), patch("app.backend_client.requests.post", return_value=response):
            response.json.return_value = {
                "ok": False,
                "error": {"type": "ValueError", "message": "Invalid module."},
            }
            with pytest.raises(ValueError, match="Invalid module"):
                rpc_call("service", "method", (), {})
            response.json.return_value = {
                "ok": False,
                "error": {"type": "RuntimeError", "message": "Backend unavailable"},
            }
            with pytest.raises(BackendError, match="Backend unavailable"):
                rpc_call("service", "method", (), {})
            response.json.return_value = {"ok": False}
            with pytest.raises(BackendError, match="Backend request failed"):
                rpc_call("service", "method", (), {})


@pytest.mark.parametrize("project", FRONTEND_PROJECTS)
def test_remote_service_forwards_dynamic_methods_and_blocks_private_names(project):
    with project_imports(project):
        from app.backend_client import RemoteService

        service = RemoteService("target_service")
        with patch("app.backend_client.rpc_call", return_value="result") as rpc_call:
            assert service.fetch(1, active=True) == "result"
        rpc_call.assert_called_once_with("target_service", "fetch", (1,), {"active": True})
        with pytest.raises(AttributeError):
            getattr(service, "_private")


@pytest.mark.parametrize("project", BACKEND_PROJECTS)
def test_rpc_to_jsonable_handles_supported_and_fallback_types(project):
    with project_imports(project):
        from app.rpc import to_jsonable

        @dataclass
        class Payload:
            amount: Decimal
            created: date

        value = {
            "record": Payload(Decimal("2.50"), date(2026, 6, 28)),
            "timestamp": datetime(2026, 6, 28, 12, 30, 45),
            "set": {1, 2},
            "fallback": SimpleNamespace(value=1),
        }
        converted = to_jsonable(value)
        assert converted["record"] == {"amount": 2.5, "created": "2026-06-28"}
        assert converted["timestamp"] == "2026-06-28 12:30:45"
        assert sorted(converted["set"]) == [1, 2]
        assert converted["fallback"].startswith("namespace(")


@pytest.mark.parametrize("project", BACKEND_PROJECTS)
def test_rpc_endpoint_enforces_token_target_and_public_callable(project):
    with project_imports(project):
        from app import rpc as rpc_module

        app = Flask(__name__)
        app.config["INTERNAL_TOKEN"] = "secret"
        app.register_blueprint(rpc_module.rpc_bp)
        client = app.test_client()
        assert client.get("/health").get_json() == {"ok": True}
        assert client.post("/rpc", json={}).status_code == 401
        headers = {"X-Internal-Token": "secret"}
        assert client.post("/rpc", json={"target": "missing", "method": "run"}, headers=headers).status_code == 404

        target = SimpleNamespace(public=lambda value=0: value + 1, _private=lambda: None, not_callable=3)
        with patch.dict(rpc_module.REGISTRY, {"test_target": target}, clear=True):
            private = client.post(
                "/rpc", json={"target": "test_target", "method": "_private"}, headers=headers
            )
            missing = client.post(
                "/rpc", json={"target": "test_target", "method": "missing"}, headers=headers
            )
            not_callable = client.post(
                "/rpc", json={"target": "test_target", "method": "not_callable"}, headers=headers
            )
            success = client.post(
                "/rpc",
                json={"target": "test_target", "method": "public", "args": [4]},
                headers=headers,
            )
        assert private.status_code == 404
        assert missing.status_code == 404
        assert not_callable.status_code == 404
        assert success.get_json() == {"ok": True, "result": 5}


@pytest.mark.parametrize("project", BACKEND_PROJECTS)
def test_rpc_endpoint_serializes_value_errors_without_http_500(project):
    with project_imports(project):
        from app import rpc as rpc_module

        def invalid():
            raise ValueError("Invalid request")

        app = Flask(__name__)
        app.config["INTERNAL_TOKEN"] = "secret"
        app.register_blueprint(rpc_module.rpc_bp)
        with patch.dict(rpc_module.REGISTRY, {"target": SimpleNamespace(run=invalid)}, clear=True):
            response = app.test_client().post(
                "/rpc",
                json={"target": "target", "method": "run"},
                headers={"X-Internal-Token": "secret"},
            )
        assert response.status_code == 200
        assert response.get_json() == {
            "ok": False,
            "error": {"type": "ValueError", "message": "Invalid request"},
        }


class FakeCursor:
    def __init__(self, one=None, many=None, lastrowid=0, execute_error=None):
        self.one = one
        self.many = many or []
        self.lastrowid = lastrowid
        self.execute_error = execute_error
        self.executions = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def execute(self, sql, params):
        self.executions.append((sql, params))
        if self.execute_error:
            raise self.execute_error

    def fetchone(self):
        return self.one

    def fetchall(self):
        return self.many


class FakeConnection:
    def __init__(self, cursor):
        self.test_cursor = cursor
        self.commit_count = 0
        self.close_count = 0

    def cursor(self):
        return self.test_cursor

    def commit(self):
        self.commit_count += 1

    def close(self):
        self.close_count += 1


def test_admin_database_helper_caches_connections_fetches_executes_and_closes():
    with project_imports("flask_admin_backend"):
        from app.db import DatabaseHelper

        app = Flask(__name__)
        helper = DatabaseHelper()
        admin_db = FakeConnection(FakeCursor(one={"id": 1}, many=[{"id": 1}], lastrowid=9))
        site_db = FakeConnection(FakeCursor())
        helper._connect = Mock(side_effect=[admin_db, site_db])
        with app.app_context():
            assert helper.get_admin_db() is admin_db
            assert helper.get_admin_db() is admin_db
            assert helper.get_site_db() is site_db
            assert helper.fetch_one(admin_db, "SELECT one", [1]) == {"id": 1}
            assert helper.fetch_all(admin_db, "SELECT many") == [{"id": 1}]
            assert helper.execute(admin_db, "INSERT row", ("value",)) == 9
            assert admin_db.commit_count == 1
            assert admin_db.test_cursor.executions == [
                ("SELECT one", [1]),
                ("SELECT many", ()),
                ("INSERT row", ("value",)),
            ]
            helper.close_db()
        assert helper._connect.call_args_list[0].args == ("admin",)
        assert helper._connect.call_args_list[1].args == ("website",)
        assert admin_db.close_count == 1
        assert site_db.close_count == 1


def test_discussion_database_helper_caches_fetches_executes_and_closes():
    with project_imports("flask_discussion_backend"):
        from app.db import DatabaseHelper

        app = Flask(__name__)
        helper = DatabaseHelper()
        connection = FakeConnection(FakeCursor(one={"id": 1}, many=[1, 2], lastrowid=12))
        helper._connect = Mock(return_value=connection)
        with app.app_context():
            assert helper.get_db() is connection
            assert helper.get_db() is connection
            assert helper.fetch_one("SELECT one", (1,)) == {"id": 1}
            assert helper.fetch_all("SELECT all") == [1, 2]
            assert helper.execute("INSERT row") == 12
            assert connection.commit_count == 1
            helper.close_db()
        helper._connect.assert_called_once_with()
        assert connection.close_count == 1


@pytest.mark.parametrize(
    ("project", "registry_name"),
    [
        ("flask_admin_frontend", "ActiveSessionRegistry"),
        ("flask_discussion_frontend", "ActiveSessionRegistry"),
    ],
)
def test_active_session_registry_issues_replaces_and_conditionally_revokes(project, registry_name):
    with project_imports(project):
        from app.auth import session as session_module

        registry = getattr(session_module, registry_name)()
        registry.issue("7", "first")
        assert registry.is_current(7, "first") is True
        registry.issue(7, "second")
        assert registry.is_current(7, "first") is False
        assert registry.is_current(7, "second") is True
        registry.revoke(7, "wrong")
        assert registry.is_current(7, "second") is True
        registry.revoke(7, "second")
        assert registry.is_current(7, "second") is False
        registry.issue(8, "nonce")
        registry.revoke("invalid")
        assert registry.is_current(8, "nonce") is True
        registry.clear()
        assert registry.is_current(8, "nonce") is False


@pytest.mark.parametrize("project", FRONTEND_PROJECTS)
def test_rate_limiter_expires_old_attempts_and_clear_removes_key(project):
    with project_imports(project):
        from app.security_controls import InMemoryRateLimiter

        limiter = InMemoryRateLimiter()
        with patch("app.security_controls.time.time", return_value=100):
            limiter.record("login")
            limiter.record("login")
            assert limiter.is_limited("login", limit=2, window_seconds=60) is True
        with patch("app.security_controls.time.time", return_value=161):
            assert limiter.is_limited("login", limit=2, window_seconds=60) is False
        limiter.record("login")
        limiter.clear("login")
        assert limiter.is_limited("login", limit=1, window_seconds=60) is False


def test_database_module_wrappers_and_connection_configuration(monkeypatch):
    with project_imports("flask_admin_backend"):
        from app import db as db_module

        monkeypatch.setenv("DB_PORT", "3307")
        connect = Mock(return_value="connection")
        with patch.object(db_module.pymysql, "connect", connect):
            assert db_module.DatabaseHelper()._connect("custom") == "connection"
        assert connect.call_args.kwargs["port"] == 3307
        assert connect.call_args.kwargs["database"] == "custom"

        helper = Mock()
        helper.get_admin_db.return_value = "admin"
        helper.get_site_db.return_value = "site"
        helper.fetch_one.return_value = "one"
        helper.fetch_all.return_value = ["many"]
        helper.execute.return_value = 9
        with patch.object(db_module, "db_helper", helper):
            assert db_module.get_admin_db() == "admin"
            assert db_module.get_site_db() == "site"
            assert db_module.fetch_one("db", "sql", (1,)) == "one"
            assert db_module.fetch_all("db", "sql") == ["many"]
            assert db_module.execute("db", "sql") == 9
            db_module.close_db("error")
        helper.close_db.assert_called_once_with("error")

    with project_imports("flask_discussion_backend"):
        from app import db as db_module

        monkeypatch.setenv("DB_PORT", "3308")
        connect = Mock(return_value="connection")
        with patch.object(db_module.pymysql, "connect", connect):
            assert db_module.DatabaseHelper()._connect() == "connection"
        assert connect.call_args.kwargs["port"] == 3308

        helper = Mock()
        helper.get_db.return_value = "db"
        helper.fetch_one.return_value = "one"
        helper.fetch_all.return_value = ["many"]
        helper.execute.return_value = 10
        with patch.object(db_module, "db_helper", helper):
            assert db_module.get_db() == "db"
            assert db_module.fetch_one("sql", (1,)) == "one"
            assert db_module.fetch_all("sql") == ["many"]
            assert db_module.execute("sql") == 10
            db_module.close_db("error")
        helper.close_db.assert_called_once_with("error")
