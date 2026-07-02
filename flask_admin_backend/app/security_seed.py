import json
from pathlib import Path


def seed_security_alerts(app, log_path, enabled_rules, emit_event):
    """Seed trigger events and let the real correlator produce example alerts."""
    rules = {
        rule.strip()
        for rule in str(enabled_rules or "").split(",")
        if rule.strip()
    }
    if not log_path or not rules:
        return

    existing_alerts = _existing_alert_actions(log_path)
    with app.app_context():
        if (
            "session_validation" in rules
            and "repeated_session_validation_failures" not in existing_alerts
        ):
            for _ in range(3):
                emit_event(
                    "session_validation_failed",
                    outcome="failure",
                    source_ip="192.0.2.30",
                    reason="seed_invalid_session",
                )

        if "password_reset" in rules and "password_reset_abuse" not in existing_alerts:
            emit_event(
                "password_reset_request_rate_limited",
                outcome="blocked",
                source_ip="192.0.2.40",
                reason="seed_rate_limit_reached",
            )

        if (
            "service_authentication" in rules
            and "invalid_internal_service_authentication" not in existing_alerts
        ):
            emit_event(
                "service_authentication_failure",
                outcome="failure",
                source_ip="192.0.2.50",
                reason="seed_invalid_internal_token",
            )

        if "application_error" in rules and "application_error_burst" not in existing_alerts:
            for _ in range(5):
                emit_event(
                    "application_error",
                    outcome="error",
                    reason="seed_application_error",
                )


def _existing_alert_actions(log_path):
    actions = set()
    active_path = Path(log_path)
    for candidate in active_path.parent.glob(f"{active_path.name}*"):
        try:
            with candidate.open("r", encoding="utf-8") as log_file:
                for line in log_file:
                    try:
                        event = json.loads(line)
                    except (TypeError, ValueError):
                        continue
                    if (
                        isinstance(event, dict)
                        and event.get("event_name") == "security_alert_triggered"
                    ):
                        actions.add(str(event.get("action", "")))
        except OSError:
            continue
    return actions

