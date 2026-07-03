from __future__ import annotations

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from flask import Blueprint, Flask, g, request, session

from support import project_imports


LOGGING_PROJECTS = (
    "flask_admin_backend",
    "flask_admin_frontend",
    "flask_discussion_backend",
    "flask_discussion_frontend",
)


class CaptureHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.events = []

    def emit(self, record):
        event = getattr(record, "security_event", None)
        if isinstance(event, dict):
            self.events.append(event)


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_restructured_loggers_format_plain_records_and_sanitize_nested_details(project):
    with project_imports(project):
        from app.logs_monitoring.security_event_logger import (
            SecurityJsonFormatter,
            _sanitize_field,
            normalize_log_name,
            pseudonymize_identifier,
        )

        record = logging.LogRecord("test", logging.INFO, __file__, 1, "line\r\nbreak", (), None)
        event = json.loads(SecurityJsonFormatter(lambda: 41).format(record))

        assert event == {
            "event_name": "security_log",
            "log_id": 41,
            "message": "line??break",
        }
        assert record.security_event == event
        assert normalize_log_name("  Login Failure!  ") == "login_failure"
        assert normalize_log_name("---") == "unknown"
        assert pseudonymize_identifier(None) == "anonymous"
        assert pseudonymize_identifier(" User@Example.com ") == pseudonymize_identifier(
            "user@example.com"
        )
        assert _sanitize_field(
            "details",
            {
                "api_token": "secret",
                "items": [{"password": "hidden"}, "safe\nvalue"],
            },
        ) == {
            "api_token": "[REDACTED]",
            "items": [{"password": "[REDACTED]"}, "safe?value"],
        }


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_numeric_log_id_sequence_recovers_from_corrupt_and_unavailable_counter(
    project, tmp_path
):
    with project_imports(project):
        from app.logs_monitoring.security_event_logger import NumericLogIdSequence

        counter = tmp_path / "counter"
        counter.write_text("not-an-integer", encoding="utf-8")
        sequence = NumericLogIdSequence(counter)
        assert sequence.next() == 1
        assert counter.read_text(encoding="utf-8") == "1"

        counter.write_text("40", encoding="utf-8")
        assert sequence.next() == 41
        assert counter.read_text(encoding="utf-8") == "41"

        unavailable_counter = NumericLogIdSequence(tmp_path)
        assert unavailable_counter.next() == 1
        assert unavailable_counter.next() == 2


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_correlator_combines_integrity_failures_and_alerts_again_after_cooldown(project):
    with project_imports(project):
        from app.logs_monitoring.security_alert_detector import SecurityEventCorrelator

        now = [1000.0]
        correlator = SecurityEventCorrelator(clock=lambda: now[0])

        alerts = []
        for log_id, event_name in enumerate(
            ("csrf_validation_failed", "authorization_failure", "csrf_validation_failed"),
            start=1,
        ):
            alerts.extend(
                correlator.evaluate(
                    {
                        "log_id": log_id,
                        "event_name": event_name,
                        "source_ip": "192.0.2.8",
                    }
                )
            )
            now[0] += 1

        assert alerts[-1]["action"] == "repeated_request_integrity_failures"
        assert alerts[-1]["evidence_log_ids"] == [1, 2, 3]
        assert correlator.evaluate({"event_name": "security_alert_triggered"}) == []

        now[0] += 601
        second_alerts = []
        for log_id in range(4, 7):
            second_alerts.extend(
                correlator.evaluate(
                    {
                        "log_id": log_id,
                        "event_name": "authorization_failure",
                        "source_ip": "192.0.2.8",
                    }
                )
            )
            now[0] += 1

        assert second_alerts[-1]["evidence_log_ids"] == [4, 5, 6]


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_security_seed_emits_only_rules_without_existing_alerts(project, tmp_path):
    with project_imports(project):
        from app.logs_monitoring.seed import seed_security_alerts

        log_path = tmp_path / "security.jsonl"
        rotated_path = tmp_path / "security.jsonl.1"
        rotated_path.write_text(
            "not-json\n"
            + json.dumps(
                {
                    "event_name": "security_alert_triggered",
                    "action": "password_reset_abuse",
                }
            )
            + "\n",
            encoding="utf-8",
        )
        emit_event = Mock()

        seed_security_alerts(
            Flask(__name__),
            log_path,
            "session_validation,password_reset,service_authentication,application_error",
            emit_event,
        )

        names = [call.args[0] for call in emit_event.call_args_list]
        assert names.count("session_validation_failed") == 3
        assert names.count("password_reset_request_rate_limited") == 0
        assert names.count("service_authentication_failure") == 1
        assert names.count("application_error") == 5

        emit_event.reset_mock()
        seed_security_alerts(Flask(__name__), None, "application_error", emit_event)
        seed_security_alerts(Flask(__name__), log_path, "", emit_event)
        emit_event.assert_not_called()


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_security_logging_records_forbidden_requests_and_ignores_missing_context(
    project, monkeypatch
):
    with project_imports(project):
        from app.logs_monitoring.security_event_logger import (
            configure_security_logging,
            log_security_event,
        )

        monkeypatch.delenv("SECURITY_LOG_PATH", raising=False)
        monkeypatch.delenv("SEED_SECURITY_ALERT_RULES", raising=False)
        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-secret"

        @app.get("/denied")
        def denied():
            return "denied", 403

        configure_security_logging(app, "admin_frontend", actor_session_key="admin_id")
        capture = CaptureHandler()
        app.extensions["security_logging"]["logger"].handlers = [capture]

        assert app.test_client().get("/denied").status_code == 403
        assert capture.events[-1]["event_name"] == "authorization_failure"
        assert capture.events[-1]["outcome"] == "failure"

        log_security_event("outside_context", outcome="ignored")
        empty_app = Flask("empty")
        with empty_app.app_context():
            log_security_event("missing_configuration", outcome="ignored")


def test_discussion_activity_identifiers_exclude_unsafe_target_types():
    with project_imports("flask_discussion_frontend"):
        from app.logs_monitoring.activity_audit_logger import (
            _add_safe_identifiers,
            set_activity_identifiers,
        )

        app = Flask(__name__)
        with app.test_request_context(
            "/report/12",
            method="POST",
            data={
                "target_type": "comment",
                "target_id": "22",
                "reply_to_id": "7",
            },
        ):
            request.view_args = {"report_id": 12}
            set_activity_identifiers(module_id=3, ignored=None)
            payload = {}
            _add_safe_identifiers(payload)
            assert payload == {
                "report_id": 12,
                "comment_id": "22",
                "reply_to_id": "7",
                "module_id": 3,
            }

        with app.test_request_context(
            "/report",
            method="POST",
            data={"target_type": "user", "target_id": "99", "reply_to_id": "0"},
        ):
            payload = {}
            _add_safe_identifiers(payload)
            assert payload == {}


def test_moderation_seed_skips_existing_rotated_event_and_emits_missing_one(
    tmp_path, monkeypatch
):
    with project_imports("flask_discussion_frontend"):
        from app.logs_monitoring.activity_audit_logger import _seed_moderation_logs

        monkeypatch.setenv("SEED_MODERATION_LOGS", "true")
        log_path = tmp_path / "activity.jsonl"
        rotated_path = tmp_path / "activity.jsonl.1"
        existing = {
            "timestamp": "2026-05-24T09:30:00.000Z",
            "action": "dismiss_report",
            "report_id": 2,
        }
        rotated_path.write_text(
            "invalid-json\n" + json.dumps(existing) + "\n",
            encoding="utf-8",
        )

        app = Flask(__name__)
        app.extensions["security_logging"] = {
            "log_ids": SimpleNamespace(next=Mock(return_value=71))
        }
        capture = CaptureHandler()
        logger = logging.getLogger("test.moderation.seed")
        logger.handlers = [capture]
        logger.setLevel(logging.INFO)
        logger.propagate = False

        _seed_moderation_logs(app, logger, log_path, "discussion_frontend")

        assert len(capture.events) == 1
        event = capture.events[0]
        assert event["log_id"] == 71
        assert event["event_name"] == "moderator_action"
        assert event["action"] == "delete_comment"
        assert event["comment_id"] == 2
        assert event["actor_role"] == "moderator"


def test_security_log_stream_rejects_malformed_boolean_and_oversized_events():
    with project_imports("flask_admin_frontend"):
        from app.routes.security_logs import MAX_EVENT_BYTES, _event_from_line, _sse

        assert _event_from_line("admin_backend", "not-json") is None
        assert _event_from_line("admin_backend", "[]") is None
        assert _event_from_line("admin_backend", json.dumps({"log_id": True})) is None
        assert _event_from_line("admin_backend", json.dumps({"log_id": 0})) is None
        assert _event_from_line("admin_backend", b"x" * (MAX_EVENT_BYTES + 1)) is None
        assert _event_from_line("admin_backend", "x" * (MAX_EVENT_BYTES + 1)) is None

        parsed = _event_from_line(
            "admin_backend",
            json.dumps({"log_id": 8, "service": "forged", "message": "ok"}).encode(),
        )
        assert parsed == {"log_id": 8, "service": "admin_backend", "message": "ok"}
        assert _sse("security_log", parsed).startswith("event: security_log\ndata: {")


def test_security_and_activity_log_paths_support_configured_and_default_sources(
    tmp_path, monkeypatch
):
    with project_imports("flask_admin_frontend"):
        from app.routes.security_logs import SERVICES, activity_log_paths, security_log_paths

        app = Flask(__name__)
        security_sources = {
            service: str(tmp_path / f"{service}.jsonl") for service in SERVICES
        }
        activity_sources = {
            "admin_frontend": str(tmp_path / "admin-activity.jsonl"),
            "discussion_frontend": str(tmp_path / "discussion-activity.jsonl"),
        }
        app.config["SECURITY_LOG_SOURCES"] = security_sources
        app.config["ACTIVITY_LOG_SOURCES"] = activity_sources
        with app.app_context():
            assert security_log_paths() == {
                service: Path(path) for service, path in security_sources.items()
            }
            assert activity_log_paths() == {
                service: Path(path) for service, path in activity_sources.items()
            }

        app.config.pop("SECURITY_LOG_SOURCES")
        app.config.pop("ACTIVITY_LOG_SOURCES")
        monkeypatch.setenv("SECURITY_LOG_SOURCE_ROOT", str(tmp_path / "sources"))
        monkeypatch.setenv("SECURITY_LOG_PATH", str(tmp_path / "security.jsonl"))
        monkeypatch.setenv("ACTIVITY_LOG_PATH", str(tmp_path / "activity.jsonl"))
        with app.app_context():
            assert security_log_paths()["admin_frontend"] == tmp_path / "security.jsonl"
            assert security_log_paths()["discussion_backend"] == (
                tmp_path / "sources" / "discussion_backend" / "security.jsonl"
            )
            assert activity_log_paths()["admin_frontend"] == tmp_path / "activity.jsonl"


def test_log_open_from_end_and_stream_heartbeat(tmp_path):
    with project_imports("flask_admin_frontend"):
        from app.routes import security_logs as route

        path = tmp_path / "security.jsonl"
        path.write_bytes(b"existing")
        handle = route._open_log(path, from_end=True)
        assert handle.tell() == len(b"existing")
        handle.close()
        assert route._event_from_line("admin_backend", "") is None

        with patch.object(route.time, "monotonic", side_effect=(0, 0, 16, 16)), patch.object(
            route.time, "sleep"
        ):
            stream = route.stream_security_logs(
                {}, poll_seconds=0, heartbeat_seconds=15, max_connection_seconds=60
            )
            assert "event: ready" in next(stream)
            assert next(stream) == ": keep-alive\n\n"
            stream.close()


def test_admin_security_log_views_set_streaming_headers_and_event_type():
    with project_imports("flask_admin_frontend"):
        import app

        route = __import__("app.routes.security_logs", fromlist=["security_logs"])
        flask_app = app.create_app()
        with flask_app.test_request_context("/security-logs"), patch.object(
            route, "render_template", side_effect=lambda name, **context: (name, context)
        ), patch.object(route, "log_security_event") as log:
            template, context = route.security_logs.__wrapped__()
        assert template == "security_logs.html"
        assert tuple(context["services"]) == route.SERVICES
        log.assert_called_once()

        with flask_app.test_request_context("/security-logs/stream"), patch.object(
            route, "security_log_paths", return_value={}
        ), patch.object(route, "stream_with_context", side_effect=lambda stream: stream), patch.object(
            route, "stream_security_logs", return_value=iter(("security",))
        ):
            response = route.security_logs_stream.__wrapped__()
            assert response.headers["Cache-Control"] == "no-cache, no-store"
            assert response.headers["X-Accel-Buffering"] == "no"
            assert response.mimetype == "text/event-stream"

        with flask_app.test_request_context("/activity-logs/stream"), patch.object(
            route, "activity_log_paths", return_value={}
        ), patch.object(route, "stream_with_context", side_effect=lambda stream: stream), patch.object(
            route, "stream_security_logs", return_value=iter(("activity",))
        ) as stream:
            response = route.activity_logs_stream.__wrapped__()
            assert response.headers["Cache-Control"] == "no-cache, no-store"
            assert response.headers["X-Accel-Buffering"] == "no"
            assert response.mimetype == "text/event-stream"
            assert stream.call_args.kwargs["sse_event"] == "activity_log"


def test_admin_activity_logging_persists_module_metadata_and_tolerates_logger_failure(
    tmp_path, monkeypatch
):
    with project_imports("flask_admin_frontend"):
        from app.logs_monitoring.activity_audit_logger import (
            configure_activity_logging,
            set_activity_result,
        )

        log_path = tmp_path / "activity.jsonl"
        monkeypatch.setenv("ACTIVITY_LOG_PATH", str(log_path))
        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-secret"
        main = Blueprint("main", __name__)

        @main.post("/modules")
        def modules():
            session["admin_id"] = 5
            set_activity_result("failure", changed_fields=["module_name"])
            return "", 500

        configure_activity_logging(app, "admin_frontend", actor_session_key="admin_id")
        app.register_blueprint(main)
        capture = CaptureHandler()
        logger = app.extensions["activity_logging"]["logger"]
        logger.handlers = [capture]

        response = app.test_client().post(
            "/modules",
            data={
                "action": "update_access",
                "module_id": "9",
                "account_status": "disabled",
            },
        )
        assert response.status_code == 500
        assert capture.events[-1]["target_module_id"] == "9"
        assert capture.events[-1]["account_status"] == "disabled"
        assert capture.events[-1]["outcome"] == "failure"
        assert log_path.exists()

        with patch.object(logger, "info", side_effect=RuntimeError("logger unavailable")):
            assert app.test_client().post(
                "/modules", data={"action": "delete", "module_id": "9"}
            ).status_code == 500


def test_discussion_activity_logging_records_request_and_dynamic_identifiers(
    tmp_path, monkeypatch
):
    with project_imports("flask_discussion_frontend"):
        from app.logs_monitoring.activity_audit_logger import (
            configure_activity_logging,
            set_activity_identifiers,
        )

        monkeypatch.setenv("ACTIVITY_LOG_PATH", str(tmp_path / "activity.jsonl"))
        monkeypatch.delenv("SEED_MODERATION_LOGS", raising=False)
        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-secret"
        main = Blueprint("main", __name__)

        @main.post("/thread/<int:thread_id>/report")
        def report(thread_id):
            session["user_id"] = 7
            session["role"] = "student"
            set_activity_identifiers(module_id=3)
            return "", 302

        configure_activity_logging(app, "discussion_frontend", actor_session_key="user_id")
        app.register_blueprint(main)
        capture = CaptureHandler()
        logger = app.extensions["activity_logging"]["logger"]
        logger.handlers = [capture]

        response = app.test_client().post(
            "/thread/10/report",
            data={"target_type": "comment", "target_id": "20", "reply_to_id": "4"},
        )
        assert response.status_code == 302
        event = capture.events[-1]
        assert event["event_name"] == "user_action"
        assert event["action"] == "submit_report"
        assert event["thread_id"] == 10
        assert event["comment_id"] == "20"
        assert event["reply_to_id"] == "4"
        assert event["module_id"] == 3

        with patch.object(logger, "info", side_effect=RuntimeError("logger unavailable")):
            assert app.test_client().post(
                "/thread/10/report", data={"target_type": "thread", "target_id": "10"}
            ).status_code == 302


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_all_correlator_rules_trigger_and_filter_evidence(project):
    with project_imports(project):
        from app.logs_monitoring.security_alert_detector import SecurityEventCorrelator

        now = [1000.0]
        correlator = SecurityEventCorrelator(clock=lambda: now[0])
        alerts = []
        for log_id in range(1, 6):
            alerts.extend(
                correlator.evaluate(
                    {
                        "log_id": log_id,
                        "event_name": "authn_login_failure",
                        "source_ip": "192.0.2.1",
                        "subject": f"subject-{log_id}",
                    }
                )
            )
            now[0] += 1
        assert {alert["action"] for alert in alerts} == {
            "possible_password_spraying",
            "repeated_login_failures",
        }

        session_alerts = []
        for log_id in range(10, 13):
            session_alerts.extend(
                correlator.evaluate(
                    {
                        "log_id": log_id,
                        "event_name": "session_validation_failed",
                        "source_ip": "192.0.2.2",
                    }
                )
            )
        assert session_alerts[-1]["action"] == "repeated_session_validation_failures"

        assert correlator.evaluate(
            {
                "log_id": 20,
                "event_name": "password_reset_rate_limited",
                "source_ip": "192.0.2.3",
            }
        )[0]["action"] == "password_reset_abuse"
        assert correlator.evaluate(
            {
                "log_id": 21,
                "event_name": "service_authentication_failure",
                "source_ip": "192.0.2.4",
            }
        )[0]["severity"] == "critical"

        application_alerts = []
        for log_id in range(30, 35):
            application_alerts.extend(
                correlator.evaluate(
                    {"log_id": log_id, "event_name": "application_error", "service": project}
                )
            )
        assert application_alerts[-1]["action"] == "application_error_burst"


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_all_security_loggers_cover_payload_fields_fallbacks_and_configuration_failure(
    project, tmp_path, monkeypatch
):
    with project_imports(project):
        from app.logs_monitoring.security_event_logger import (
            configure_security_logging,
            log_security_event,
            next_log_id,
            sanitize_log_value,
        )

        monkeypatch.setenv("SECURITY_LOG_PATH", str(tmp_path / project / "security.jsonl"))
        monkeypatch.setenv("SECURITY_LOG_MAX_BYTES", "invalid")
        monkeypatch.delenv("LOG_ID_COUNTER_PATH", raising=False)
        monkeypatch.delenv("SEED_SECURITY_ALERT_RULES", raising=False)
        app = Flask(__name__)
        app.config["SECRET_KEY"] = "test-secret"
        configure_security_logging(app, project, actor_session_key="actor_id")
        capture = CaptureHandler()
        logger = app.extensions["security_logging"]["logger"]
        logger.handlers = [capture]

        with app.test_request_context("/event", headers={"User-Agent": "test"}):
            session["actor_id"] = 7
            session["role"] = "tester"
            log_security_event(
                "Detailed Event",
                outcome="success",
                actor_type="user",
                reason="tested",
                count=3,
            )
        event = capture.events[-1]
        assert event["actor_id"] == 7
        assert event["actor_role"] == "tester"
        assert event["actor_type"] == "user"
        assert event["reason"] == "tested"
        assert event["count"] == 3
        assert sanitize_log_value(True) is True

        with app.app_context(), patch.object(
            logger, "log", side_effect=RuntimeError("logger unavailable")
        ):
            log_security_event("failure", outcome="failure")

        assert isinstance(next_log_id(), int)


@pytest.mark.parametrize("project", LOGGING_PROJECTS)
def test_password_reset_security_seed_emits_when_no_prior_alert_exists(project, tmp_path):
    with project_imports(project):
        from app.logs_monitoring.seed import seed_security_alerts

        emit_event = Mock()
        seed_security_alerts(
            Flask(__name__), tmp_path / "security.jsonl", "password_reset", emit_event
        )
        emit_event.assert_called_once_with(
            "password_reset_request_rate_limited",
            outcome="blocked",
            source_ip="192.0.2.40",
            reason="seed_rate_limit_reached",
        )
