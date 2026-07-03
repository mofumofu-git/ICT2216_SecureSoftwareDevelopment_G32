from __future__ import annotations

import json
import logging
import os
import re
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def clear_app_package():
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


@contextmanager
def project_imports(project_dir):
    clear_app_package()
    sys.path.insert(0, str(ROOT / project_dir))
    try:
        yield
    finally:
        sys.path.remove(str(ROOT / project_dir))
        clear_app_package()


class CaptureHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append(record)

    @property
    def events(self):
        return [record.security_event for record in self.records if hasattr(record, "security_event")]


def install_capture_handler(logger, capture):
    for handler in logger.handlers:
        handler.close()
    logger.handlers = [capture]


def extract_csrf_token(response):
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.get_data(as_text=True))
    if match is None:
        raise AssertionError("CSRF token not found")
    return match.group(1)


class SecurityLoggingTests(unittest.TestCase):
    def test_security_correlator_detects_bursts_and_applies_cooldown(self):
        with project_imports("flask_admin_frontend"):
            from app.logs_monitoring.security_alert_detector import SecurityEventCorrelator

            now = [1000.0]
            correlator = SecurityEventCorrelator(clock=lambda: now[0])
            alerts = []
            for log_id in range(1, 6):
                alerts.extend(
                    correlator.evaluate(
                        {
                            "log_id": log_id,
                            "service": "admin_frontend",
                            "event_name": "authn_login_failure",
                            "source_ip": "192.0.2.10",
                            "subject": "sha256:same-account",
                        }
                    )
                )
                now[0] += 1

            self.assertEqual(len(alerts), 1)
            self.assertEqual(alerts[0]["action"], "repeated_login_failures")
            self.assertEqual(alerts[0]["severity"], "high")
            self.assertEqual(alerts[0]["evidence_log_ids"], [1, 2, 3, 4, 5])

            cooldown_alerts = correlator.evaluate(
                {
                    "log_id": 6,
                    "service": "admin_frontend",
                    "event_name": "authn_login_failure",
                    "source_ip": "192.0.2.10",
                    "subject": "sha256:same-account",
                }
            )
            self.assertEqual(cooldown_alerts, [])

    def test_security_correlator_detects_password_spraying(self):
        with project_imports("flask_discussion_frontend"):
            from app.logs_monitoring.security_alert_detector import SecurityEventCorrelator

            correlator = SecurityEventCorrelator(clock=lambda: 1000.0)
            alerts = []
            for log_id in range(1, 4):
                alerts.extend(
                    correlator.evaluate(
                        {
                            "log_id": log_id,
                            "service": "discussion_frontend",
                            "event_name": "authn_login_failure",
                            "source_ip": "198.51.100.20",
                            "subject": f"sha256:account-{log_id}",
                        }
                    )
                )

            spray_alert = next(
                alert for alert in alerts if alert["action"] == "possible_password_spraying"
            )
            self.assertEqual(spray_alert["distinct_subject_count"], 3)
            self.assertEqual(spray_alert["evidence_log_ids"], [1, 2, 3])

    def test_documented_session_password_reset_and_application_error_rules(self):
        with project_imports("flask_admin_frontend"):
            from app.logs_monitoring.security_alert_detector import SecurityEventCorrelator

            correlator = SecurityEventCorrelator(clock=lambda: 1000.0)

            session_alerts = []
            for log_id in range(1, 4):
                session_alerts.extend(
                    correlator.evaluate(
                        {
                            "log_id": log_id,
                            "service": "admin_frontend",
                            "event_name": "session_validation_failed",
                            "source_ip": "192.0.2.30",
                        }
                    )
                )
            self.assertEqual(
                session_alerts[-1]["action"],
                "repeated_session_validation_failures",
            )

            password_alerts = correlator.evaluate(
                {
                    "log_id": 4,
                    "service": "discussion_frontend",
                    "event_name": "password_reset_request_rate_limited",
                    "source_ip": "192.0.2.40",
                }
            )
            self.assertEqual(password_alerts[0]["action"], "password_reset_abuse")

            application_alerts = []
            for log_id in range(5, 10):
                application_alerts.extend(
                    correlator.evaluate(
                        {
                            "log_id": log_id,
                            "service": "admin_frontend",
                            "event_name": "application_error",
                        }
                    )
                )
            self.assertEqual(application_alerts[-1]["action"], "application_error_burst")

    def test_numeric_log_id_sequence_persists_across_instances(self):
        with tempfile.TemporaryDirectory() as temp_dir, project_imports("flask_admin_frontend"):
            from app.logs_monitoring.security_event_logger import NumericLogIdSequence

            counter_path = Path(temp_dir) / ".log_id_counter"
            first_sequence = NumericLogIdSequence(counter_path)
            self.assertEqual(first_sequence.next(), 1)
            self.assertEqual(first_sequence.next(), 2)

            restarted_sequence = NumericLogIdSequence(counter_path)
            self.assertEqual(restarted_sequence.next(), 3)

    def test_activity_logger_records_safe_admin_action_without_form_content(self):
        with project_imports("flask_admin_frontend"):
            from flask import Blueprint, Flask, request, session

            from app.logs_monitoring.activity_audit_logger import configure_activity_logging, set_activity_result

            flask_app = Flask(__name__)
            flask_app.config["SECRET_KEY"] = "test-secret"
            main_bp = Blueprint("main", __name__)

            @main_bp.post("/users")
            def users():
                session["admin_id"] = 7
                session["role"] = "administrator"
                if request.form.get("action") == "update_details":
                    set_activity_result("success", changed_fields=["user_name", "cohort"])
                return "", 302

            configure_activity_logging(flask_app, "admin_frontend", actor_session_key="admin_id")
            flask_app.register_blueprint(main_bp)
            capture = CaptureHandler()
            install_capture_handler(flask_app.extensions["activity_logging"]["logger"], capture)

            response = flask_app.test_client().post(
                "/users",
                data={
                    "action": "update_details",
                    "user_id": "42",
                    "user_name": "Private Name",
                    "user_email": "private@example.com",
                    "password": "never-log-this",
                },
            )

            self.assertEqual(response.status_code, 302)
            event = capture.events[-1]
            self.assertEqual(event["event_name"], "admin_action")
            self.assertEqual(event["action"], "update_user_details")
            self.assertIsInstance(event["log_id"], int)
            self.assertGreater(event["log_id"], 0)
            self.assertEqual(event["actor_id"], 7)
            self.assertEqual(event["target_user_id"], "42")
            self.assertEqual(event["http_method"], "POST")
            self.assertEqual(event["changed_field"], "user_name, cohort")
            serialized = json.dumps(event)
            self.assertNotIn("Private Name", serialized)
            self.assertNotIn("private@example.com", serialized)
            self.assertNotIn("never-log-this", serialized)

            flask_app.test_client().post(
                "/users",
                data={"action": "set_role", "user_id": "43", "is_moderator": "1"},
            )
            role_event = capture.events[-1]
            self.assertEqual(role_event["action"], "change_user_role")
            self.assertEqual(role_event["target_user_id"], "43")
            self.assertEqual(role_event["assigned_role"], "moderator")
            self.assertNotIn("is_moderator", role_event)

    def test_moderator_activity_uses_canonical_event_and_action_names(self):
        with project_imports("flask_discussion_frontend"):
            from app.logs_monitoring.activity_audit_logger import _resolve_action, _resolve_event_name

            endpoint = "main.moderator_dismiss_report"
            self.assertEqual(_resolve_event_name(endpoint), "moderator_action")
            self.assertEqual(_resolve_action(endpoint), "dismiss_report")

    def test_account_activity_actions_are_role_neutral(self):
        for project_dir in ("flask_admin_frontend", "flask_discussion_frontend"):
            with self.subTest(project_dir=project_dir), project_imports(project_dir):
                from flask import Flask

                from app.logs_monitoring.activity_audit_logger import _resolve_action

                flask_app = Flask(__name__)
                with flask_app.test_request_context(
                    "/account",
                    method="POST",
                    data={"action": "password"},
                ):
                    self.assertEqual(_resolve_action("main.account"), "change_password")

    def test_security_logger_persists_json_lines_when_path_is_configured(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "security.jsonl"
            with patch.dict(os.environ, {"SECURITY_LOG_PATH": str(log_path)}), project_imports(
                "flask_admin_frontend"
            ):
                import app
                from app.logs_monitoring.security_event_logger import log_security_event

                flask_app = app.create_app()
                logger = flask_app.extensions["security_logging"]["logger"]
                try:
                    with flask_app.app_context():
                        log_security_event("persistent_test", outcome="success")

                    for handler in logger.handlers:
                        handler.flush()

                    events = [
                        json.loads(line)
                        for line in log_path.read_text(encoding="utf-8").splitlines()
                    ]
                    self.assertEqual(events[-1]["event_name"], "persistent_test")
                    self.assertIsInstance(events[-1]["log_id"], int)
                    self.assertGreater(events[-1]["log_id"], 0)
                    self.assertEqual(events[-1]["service"], "admin_frontend")
                finally:
                    for handler in logger.handlers:
                        handler.close()
                    logger.handlers.clear()

    def test_admin_log_stream_combines_history_and_new_events(self):
        with tempfile.TemporaryDirectory() as temp_dir, project_imports("flask_admin_frontend"):
            from app.routes.security_logs import SERVICES, _event_from_line, stream_security_logs

            self.assertIsNone(
                _event_from_line(
                    "admin_frontend",
                    json.dumps({"timestamp": "2026-01-01T00:00:00Z", "event": "missing_id"}),
                )
            )
            self.assertIsNone(
                _event_from_line(
                    "admin_frontend",
                    json.dumps({"log_id": "legacy-uuid", "event": "non_numeric_id"}),
                )
            )

            paths = {service: Path(temp_dir) / f"{service}.jsonl" for service in SERVICES}
            paths["discussion_backend"].write_text(
                json.dumps(
                    {
                        "log_id": 1,
                        "timestamp": "2026-01-01T00:00:00Z",
                        "event": "history",
                        "service": "forged",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            generator = stream_security_logs(paths, poll_seconds=0.001, heartbeat_seconds=60)
            try:
                self.assertIn("event: ready", next(generator))
                historical = next(generator)
                self.assertIn('"event":"history"', historical)
                self.assertIn('"service":"discussion_backend"', historical)

                paths["admin_backend"].write_text(
                    json.dumps(
                        {
                            "log_id": 2,
                            "timestamp": "2026-01-01T00:00:01Z",
                            "event": "new_event",
                        }
                    )
                    + "\n",
                    encoding="utf-8",
                )
                live = next(generator)
                self.assertIn('"event":"new_event"', live)
                self.assertIn('"service":"admin_backend"', live)
            finally:
                generator.close()

    def test_frontends_log_authentication_and_csrf_events_without_credentials(self):
        cases = (
            ("flask_discussion_frontend", "authenticate_user"),
            ("flask_admin_frontend", "authenticate_admin"),
        )
        for project_dir, method_name in cases:
            with self.subTest(project_dir=project_dir), project_imports(project_dir):
                import app

                flask_app = app.create_app()
                flask_app.config.update(TESTING=True)
                capture = CaptureHandler()
                install_capture_handler(flask_app.extensions["security_logging"]["logger"], capture)
                client = flask_app.test_client()

                login_page = client.get("/login")
                csrf_token = extract_csrf_token(login_page)

                missing_csrf = client.post(
                    "/login",
                    data={"email": "attacker@example.com", "password": "never-log-this"},
                )
                self.assertEqual(missing_csrf.status_code, 400)

                auth_service = sys.modules["app.auth.routes"].auth_service
                with patch.object(auth_service, method_name, side_effect=ValueError("Invalid credentials")):
                    failed_login = client.post(
                        "/login",
                        data={
                            "email": "attacker@example.com",
                            "password": "never-log-this",
                            "csrf_token": csrf_token,
                        },
                    )
                self.assertEqual(failed_login.status_code, 200)

                event_names = [event["event_name"] for event in capture.events]
                self.assertIn("csrf_validation_failed", event_names)
                self.assertIn("authn_login_failure", event_names)
                serialized_events = json.dumps(capture.events)
                self.assertNotIn("attacker@example.com", serialized_events)
                self.assertNotIn("never-log-this", serialized_events)
                auth_event = next(
                    event for event in capture.events
                    if event["event_name"] == "authn_login_failure"
                )
                self.assertRegex(auth_event["subject"], r"^sha256:[0-9a-f]{16}$")

    def test_backends_log_invalid_service_authentication(self):
        for project_dir in ("flask_discussion_backend", "flask_admin_backend"):
            with self.subTest(project_dir=project_dir), project_imports(project_dir):
                import app

                flask_app = app.create_app()
                flask_app.config.update(TESTING=True)
                capture = CaptureHandler()
                install_capture_handler(flask_app.extensions["security_logging"]["logger"], capture)

                response = flask_app.test_client().post(
                    "/rpc",
                    json={"target": "auth_service", "method": "authenticate_user"},
                    headers={"X-Internal-Token": "invalid-secret-value"},
                )

                self.assertEqual(response.status_code, 401)
                event = next(
                    item for item in capture.events
                    if item["event_name"] == "service_authentication_failure"
                )
                self.assertEqual(event["outcome"], "failure")
                self.assertNotIn("invalid-secret-value", json.dumps(capture.events))
                alert = next(
                    item for item in capture.events
                    if item["event_name"] == "security_alert_triggered"
                )
                self.assertEqual(alert["action"], "invalid_internal_service_authentication")
                self.assertEqual(alert["severity"], "critical")
                self.assertEqual(alert["evidence_log_ids"], [event["log_id"]])

    def test_security_logger_sanitizes_injection_and_redacts_sensitive_fields(self):
        with project_imports("flask_discussion_frontend"):
            import app
            from app.logs_monitoring.security_event_logger import SecurityJsonFormatter, log_security_event

            flask_app = app.create_app()
            flask_app.config.update(TESTING=True)
            capture = CaptureHandler()
            install_capture_handler(flask_app.extensions["security_logging"]["logger"], capture)

            with flask_app.test_request_context("/login"):
                log_security_event(
                    "test_security_event",
                    outcome="failure",
                    note="first line\r\nFORGED EVENT",
                    password="never-log-this",
                    authorization="Bearer never-log-this",
                    csrf_token="never-log-this",
                )

            record = capture.records[-1]
            event = record.security_event
            self.assertNotIn("\r", event["note"])
            self.assertNotIn("\n", event["note"])
            self.assertEqual(event["password"], "[REDACTED]")
            self.assertEqual(event["authorization"], "[REDACTED]")
            self.assertEqual(event["csrf_token"], "[REDACTED]")

            encoded = SecurityJsonFormatter().format(record)
            self.assertEqual(len(encoded.splitlines()), 1)
            self.assertEqual(json.loads(encoded)["event_name"], "test_security_event")

    def test_logging_failure_does_not_break_application_code(self):
        with project_imports("flask_admin_frontend"):
            import app
            from app.logs_monitoring.security_event_logger import log_security_event

            flask_app = app.create_app()
            logger = flask_app.extensions["security_logging"]["logger"]
            with flask_app.app_context(), patch.object(logger, "log", side_effect=RuntimeError("log unavailable")):
                log_security_event("test_failure", outcome="failure")

if __name__ == "__main__":
    unittest.main()
