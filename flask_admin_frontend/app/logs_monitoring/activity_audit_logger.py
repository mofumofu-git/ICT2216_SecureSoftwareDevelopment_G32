import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import g, request, session

from .security_event_logger import (
    SecurityJsonFormatter,
    next_log_id,
    normalize_log_name,
    sanitize_log_value,
)


_USER_ACTIONS = {
    "create": "create_user",
    "set_role": "change_user_role",
    "update_details": "update_user_details",
    "set_status": "change_user_status",
    "delete": "delete_user",
}
_MODULE_ACTIONS = {
    "create": "create_module",
    "edit": "update_module",
    "update_staff": "update_module_moderators",
    "update_access": "update_module_access",
    "delete": "delete_module",
}


def _resolve_action(endpoint):
    if endpoint == "main.users":
        return _USER_ACTIONS.get(request.form.get("action", ""))
    if endpoint == "main.modules":
        return _MODULE_ACTIONS.get(request.form.get("action", ""))
    if endpoint == "main.account":
        return {
            "profile": "update_profile",
            "password": "change_password",
        }.get(request.form.get("action", ""))
    return None


def set_activity_result(outcome, **details):
    """Attach a domain-level result to the current request's audit record."""
    g.activity_outcome = outcome
    g.activity_details = details


def configure_activity_logging(app, service_name, *, actor_session_key):
    logger = logging.getLogger(f"activity.{service_name}")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    for existing_handler in logger.handlers:
        existing_handler.close()
    logger.handlers.clear()

    formatter = SecurityJsonFormatter()
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    log_path = os.environ.get("ACTIVITY_LOG_PATH")
    if log_path:
        try:
            Path(log_path).parent.mkdir(parents=True, exist_ok=True)
            file_handler = RotatingFileHandler(
                log_path,
                maxBytes=int(os.environ.get("ACTIVITY_LOG_MAX_BYTES", str(10 * 1024 * 1024))),
                backupCount=int(os.environ.get("ACTIVITY_LOG_BACKUP_COUNT", "5")),
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
            os.chmod(log_path, 0o600)
        except (OSError, ValueError):
            pass

    @app.after_request
    def record_user_activity(response):
        if request.method != "POST":
            return response

        actor_id = session.get(actor_session_key)
        action = _resolve_action(request.endpoint)
        if actor_id is None or not action:
            return response

        payload = {
            "log_id": next_log_id(),
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "service": service_name,
            "event_name": "admin_action",
            "action": normalize_log_name(action),
            "outcome": getattr(
                g,
                "activity_outcome",
                "success" if 200 <= response.status_code < 400 else "failure",
            ),
            "actor_type": "administrator",
            "actor_id": sanitize_log_value(actor_id, max_length=64),
            "actor_role": sanitize_log_value(session.get("role", "administrator"), max_length=64),
            "source_ip": sanitize_log_value(request.remote_addr or "unknown", max_length=64),
            "endpoint": sanitize_log_value(request.endpoint or "unknown", max_length=128),
            "http_status": response.status_code,
            "http_method": request.method,
        }
        _add_activity_details(payload, getattr(g, "activity_details", {}))
        _add_safe_identifiers(payload)
        try:
            logger.info("", extra={"security_event": payload})
        except Exception:
            pass
        return response

    app.extensions["activity_logging"] = {"logger": logger, "service_name": service_name}


def _add_safe_identifiers(payload):
    target_user_id = request.form.get("user_id")
    if target_user_id:
        payload["target_user_id"] = sanitize_log_value(target_user_id, max_length=64)

    target_module_id = request.form.get("module_id")
    if target_module_id:
        payload["target_module_id"] = sanitize_log_value(target_module_id, max_length=64)


def _add_activity_details(payload, details):
    account_status = request.form.get("account_status")
    if account_status:
        payload["account_status"] = sanitize_log_value(account_status, max_length=64)

    if payload["action"] == "change_user_role":
        is_moderator = request.form.get("is_moderator", "0") == "1"
        payload["assigned_role"] = "moderator" if is_moderator else "student"

    changed_fields = details.get("changed_fields") if isinstance(details, dict) else None
    if isinstance(changed_fields, (list, tuple)) and changed_fields:
        payload["changed_field"] = ", ".join(
            str(sanitize_log_value(field, max_length=64)) for field in changed_fields
        )
